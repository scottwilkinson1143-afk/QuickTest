"""MySQL connection, schema creation, loading and verification for the Meadowvale dataset."""
import csv, os, ssl, sys, time
import pymysql

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = "meadowvale_supply_chain"
LOAD_ORDER = ["dim_event", "dim_date", "dim_dc", "dim_store", "dim_supplier", "dim_product", "dim_promotion",
              "bridge_event_supplier", "fact_weather_day", "fact_purchase_order_line", "fact_dc_day",
              "fact_store_day", "ml_stockout_training", "ml_stockout_scoring"]
# columns summed during verification (table -> columns)
CHECK_SUMS = {"fact_store_day": ["sales_value", "units_sold", "lost_units", "waste_units", "oos_flag"],
              "fact_dc_day": ["received_units", "dispatched_units", "waste_units"],
              "fact_purchase_order_line": ["qty_ordered", "qty_received"],
              "ml_stockout_training": ["store_closing_stock"]}


def log(msg):
    print(msg, flush=True)


class Config:
    def __init__(self, host, port, user, password, database=DEFAULT_DB, ssl_mode="auto", ssl_ca=None):
        self.host, self.port, self.user, self.password = host, int(port), user, password
        self.database = database
        self.ssl_mode = ssl_mode.lower()   # auto | require | verify | disable
        self.ssl_ca = ssl_ca


def connect(cfg, database=None, local_infile=False):
    """Connect with TLS according to cfg.ssl_mode. 'auto' tries TLS (no cert verification, which suits the
    self-signed certificate MySQL generates on install) and falls back to plain TCP if the server has no TLS."""
    base = dict(host=cfg.host, port=cfg.port, user=cfg.user, password=cfg.password, charset="utf8mb4",
                local_infile=local_infile, autocommit=False, connect_timeout=20, read_timeout=3600, write_timeout=3600)
    if database:
        base["database"] = database
    modes = {"auto": ["tls", "plain"], "require": ["tls"], "verify": ["verify"], "disable": ["plain"]}[cfg.ssl_mode]
    last = None
    for m in modes:
        kw = dict(base)
        if m == "tls":
            kw["ssl"] = {"check_hostname": False, "verify_mode": ssl.CERT_NONE}
        elif m == "verify":
            if not cfg.ssl_ca:
                sys.exit("MYSQL_SSL=verify needs MYSQL_SSL_CA (path to the server's CA certificate)")
            kw["ssl"] = {"ca": cfg.ssl_ca}
        try:
            conn = pymysql.connect(**kw)
            conn._mv_tls = m != "plain"
            return conn
        except pymysql.err.OperationalError as e:
            last = e
            code = e.args[0] if e.args else None
            if code in (1045, 1044, 1049):   # access denied / unknown db: TLS is not the problem
                raise
            continue
    raise last


def describe_server(cfg):
    conn = connect(cfg)
    cur = conn.cursor()
    cur.execute("SELECT VERSION()")
    ver = cur.fetchone()[0]
    cur.execute("SHOW GLOBAL VARIABLES WHERE Variable_name IN ('local_infile','max_allowed_packet','sql_mode')")
    v = dict(cur.fetchall())
    cur.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
    r = cur.fetchone()
    cipher = r[1] if r else ""
    info = dict(version=ver, local_infile=str(v.get("local_infile", "OFF")).upper() in ("ON", "1"),
                max_allowed_packet=int(v.get("max_allowed_packet", 4194304)), tls=bool(cipher), cipher=cipher)
    conn.close()
    return info


def existing_rows(cfg):
    conn = connect(cfg)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s AND table_name='fact_store_day'",
                (cfg.database,))
    exists = cur.fetchone()[0] > 0
    n = 0
    if exists:
        cur.execute(f"SELECT COUNT(*) FROM `{cfg.database}`.fact_store_day")
        n = cur.fetchone()[0]
    conn.close()
    return exists, n


def _statements(path, dbname):
    sql = open(path, encoding="utf-8").read().replace(DEFAULT_DB, dbname)
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    for st in sql.split(";\n"):
        if st.strip():
            yield st.strip().rstrip(";")


def create_schema(cfg):
    conn = connect(cfg)
    cur = conn.cursor()
    for st in _statements(os.path.join(HERE, "sql", "01_schema.sql"), cfg.database):
        cur.execute(st)
    conn.commit()
    conn.close()


def create_views(cfg):
    conn = connect(cfg, cfg.database)
    cur = conn.cursor()
    for f in ("02_views.sql", "03_unified_fact_view.sql"):
        for st in _statements(os.path.join(HERE, "sql", f), cfg.database):
            cur.execute(st)
    conn.commit()
    conn.close()


def try_enable_local_infile(cfg):
    try:
        conn = connect(cfg)
        conn.cursor().execute("SET GLOBAL local_infile = 1")
        conn.close()
        return True
    except pymysql.err.MySQLError as e:
        log(f"  could not enable local_infile on the server ({e.args[-1]}); using INSERTs")
        return False


def _fmt_t(s):
    s = int(s)
    return f"{s // 60}m{s % 60:02d}s" if s >= 60 else f"{s}s"


def _line_ending(path):
    """CSV files written on Windows end lines with CRLF; LOAD DATA must be told, or rows merge and values gain a stray CR."""
    with open(path, "rb") as fh:
        head = fh.read(65536)
    return "\\r\\n" if b"\r\n" in head else "\\n"


def _load_infile(cur, table, path):
    with open(path, newline="", encoding="utf-8") as fh:
        cols = next(csv.reader(fh))
    eol = _line_ending(path)
    vars_ = ", ".join(f"@v{i}" for i in range(len(cols)))
    sets = ", ".join(f"`{c}` = NULLIF(@v{i}, '')" for i, c in enumerate(cols))
    p = os.path.abspath(path).replace("\\", "/")
    cur.execute(f"""LOAD DATA LOCAL INFILE '{p}' INTO TABLE `{table}` CHARACTER SET utf8mb4
                    FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '{eol}'
                    IGNORE 1 LINES ({vars_}) SET {sets}""")


def _count_lines(path):
    with open(path, "rb") as fh:
        return sum(1 for _ in fh) - 1


def _load_inserts(conn, cur, table, path, stmt_bytes, total):
    """Multi-row INSERTs sized to the server's max_allowed_packet; commits every ~100k rows."""
    cur.max_stmt_length = stmt_bytes
    t0 = time.time()
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        cols = next(rd)
        sql = f"INSERT INTO `{table}` ({', '.join('`' + c + '`' for c in cols)}) VALUES ({', '.join(['%s'] * len(cols))})"
        buf, n, last = [], 0, 0
        for row in rd:
            buf.append([None if v == "" else v for v in row])
            if len(buf) >= 100000:
                cur.executemany(sql, buf); conn.commit(); n += len(buf); buf = []
                if total > 300000 and time.time() - last > 10:
                    el = time.time() - t0
                    rate = n / el
                    log(f"    {table}: {n:,}/{total:,} rows  {rate:,.0f} rows/s  ETA {_fmt_t((total - n) / max(rate, 1))}")
                    last = time.time()
        if buf:
            cur.executemany(sql, buf); conn.commit()


def load_all(cfg, data_dir, use_infile):
    info = describe_server(cfg)
    stmt_bytes = max(512 * 1024, min(8 * 1024 * 1024, info["max_allowed_packet"] - 256 * 1024))
    conn = connect(cfg, cfg.database, local_infile=use_infile)
    cur = conn.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("SET UNIQUE_CHECKS = 0")
    t_all = time.time()
    for table in LOAD_ORDER:
        path = os.path.join(data_dir, table + ".csv")
        if not os.path.exists(path):
            sys.exit(f"Missing {path}")
        t1 = time.time()
        total = _count_lines(path)
        done = False
        if use_infile:
            try:
                _load_infile(cur, table, path)
                conn.commit()
                done = True
            except pymysql.err.MySQLError as e:
                conn.rollback()
                log(f"  LOAD DATA LOCAL INFILE refused ({e.args[-1]}); switching to INSERTs")
                use_infile = False
        if not done:
            cur.execute(f"TRUNCATE TABLE `{table}`")
            _load_inserts(conn, cur, table, path, stmt_bytes, total)
        log(f"  {table:28s} {total:>10,} rows  {_fmt_t(time.time() - t1)}")
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    conn.commit()
    conn.close()
    return time.time() - t_all


def verify(cfg, data_dir):
    """Reconcile row counts and column totals between the CSV files and the database."""
    import pandas as pd
    conn = connect(cfg, cfg.database)
    cur = conn.cursor()
    problems = []
    for table in LOAD_ORDER:
        path = os.path.join(data_dir, table + ".csv")
        cols = CHECK_SUMS.get(table, [])
        if cols:
            df = pd.read_csv(path, usecols=cols)
            n_csv = len(df)
        else:
            n_csv = _count_lines(path)
        cur.execute(f"SELECT COUNT(*) FROM `{table}`")
        n_db = cur.fetchone()[0]
        if n_db != n_csv:
            problems.append(f"{table}: {n_db:,} rows in MySQL vs {n_csv:,} in CSV")
        for c in cols:
            cur.execute(f"SELECT SUM(`{c}`) FROM `{table}`")
            s_db = float(cur.fetchone()[0] or 0)
            s_csv = float(df[c].sum())
            if abs(s_db - s_csv) > max(0.01, 1e-9 * abs(s_csv)):
                problems.append(f"{table}.{c}: total {s_db:,.2f} in MySQL vs {s_csv:,.2f} in CSV")
        # no text value may carry a stray carriage return (sign of a line-ending mismatch)
        cur.execute("""SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s
                       AND data_type IN ('char', 'varchar')""", (cfg.database, table))
        for (c,) in cur.fetchall():
            cur.execute(f"SELECT COUNT(*) FROM `{table}` WHERE `{c}` LIKE CONCAT('%%', CHAR(13), '%%')")
            bad = cur.fetchone()[0]
            if bad:
                problems.append(f"{table}.{c}: {bad:,} values contain a stray carriage return")
    cur.execute("SHOW FULL TABLES WHERE Table_type = 'VIEW'")
    views = len(cur.fetchall())
    if views != 5:
        problems.append(f"expected 5 views, found {views}")
    conn.close()
    return problems
