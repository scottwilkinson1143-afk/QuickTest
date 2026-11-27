"""CSV-only mode: an in-process DuckDB database built from the generated CSVs, so the views, figures,
documents and question bank can be produced without a MySQL server.

The MySQL view and query SQL is reused as written; translate() rewrites the handful of MySQL-only
constructs it contains. connect() returns an object with the small part of the PyMySQL connection
API the rest of the builder uses (cursor(), execute(), fetchone(), fetchall(), DictCursor rows).
"""
import datetime as dt, os, re

import duckdb

from meadowvale.db import DEFAULT_DB, HERE, LOAD_ORDER

VIEWS = ["vw_store_day_enriched", "vw_current_stock_position", "vw_supplier_otif_monthly",
         "vw_event_impact_by_dc", "vw_fact_supply_chain"]


# ---------------------------------------------------------------- SQL translation
def _wrap_boolean_aggregates(sql):
    """MySQL sums/averages comparisons as 0/1 (SUM(x < 3)); DuckDB needs them cast to integers."""
    out, i = [], 0
    pat = re.compile(r"\b(SUM|AVG)\(", re.I)
    while True:
        m = pat.search(sql, i)
        if not m:
            out.append(sql[i:])
            return "".join(out)
        start = m.end()
        depth, j = 1, start
        while depth and j < len(sql):
            depth += {"(": 1, ")": -1}.get(sql[j], 0)
            j += 1
        inner = sql[start:j - 1]
        top = re.sub(r"\([^()]*\)", "", inner)          # ignore nested calls / IN lists
        while re.search(r"\([^()]*\)", top):
            top = re.sub(r"\([^()]*\)", "", top)
        is_bool = (not re.match(r"\s*(CASE|DISTINCT)\b", inner, re.I)
                   and re.search(r"(<>|<=|>=|=|<|>|\bIN\b|\bBETWEEN\b|\bIS\b)", top, re.I))
        inner = _wrap_boolean_aggregates(inner)
        out.append(sql[i:m.start()] + m.group(1) + "(" + (f"CAST(({inner}) AS INTEGER)" if is_bool else inner) + ")")
        i = j


def translate(sql):
    s = sql
    s = re.sub(r"^\s*USE\s+\w+\s*;?\s*$", "", s, flags=re.I | re.M)
    s = re.sub(r"_utf8mb4('[^']*')\s+COLLATE\s+\w+", r"\1", s)
    s = re.sub(r"CAST\(NULL AS CHAR\(\d+\) CHARACTER SET \w+\)\s+COLLATE\s+\w+", "CAST(NULL AS VARCHAR)", s)
    s = re.sub(r"\bCOLLATE\s+utf8mb4_\w+", "", s)
    s = re.sub(r"\bAS\s+(UN)?SIGNED\b", "AS BIGINT", s, flags=re.I)
    s = re.sub(r"\bDATE_FORMAT\(", "strftime(", s, flags=re.I)
    s = re.sub(r"\bFLOOR\(", "floor_int(", s, flags=re.I)        # MySQL FLOOR returns an integer
    s = s.replace("`", '"')
    s = s.replace("%s", "?").replace("%%", "%")   # PyMySQL placeholders
    # A comparison returned from CASE (THEN a < b) is 0/1 in MySQL; make it an integer here too.
    s = re.sub(r"\bTHEN\s+([\w.]+\s*(?:<>|<=|>=|=|<|>)\s*[\w.]+)\s+(ELSE|END)\b", r"THEN CAST((\1) AS INTEGER) \2", s, flags=re.I)
    return _wrap_boolean_aggregates(s)


def _statements(path):
    sql = open(path, encoding="utf-8").read()
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    for st in sql.split(";\n"):
        if st.strip() and not re.match(r"\s*USE\s", st, re.I):
            yield st.strip().rstrip(";")


# ---------------------------------------------------------------- a PyMySQL-shaped wrapper
class _Cursor:
    def __init__(self, con, as_dict):
        self._con, self._dict, self._rel = con, as_dict, None

    def execute(self, sql, args=None):
        q = translate(sql)
        if args:
            # MySQL compares dates with 'YYYY-MM-DD' strings; DuckDB wants real dates as parameters.
            args = [dt.date.fromisoformat(a) if isinstance(a, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a) else a for a in args]
        self._rel = self._con.execute(q, args) if args else self._con.execute(q)
        self._cols = [d[0] for d in self._rel.description] if self._rel.description else []
        return self

    def _shape(self, rows):
        return [dict(zip(self._cols, r)) for r in rows] if self._dict else rows

    def fetchall(self):
        return self._shape(self._rel.fetchall())

    def fetchone(self):
        r = self._rel.fetchone()
        return None if r is None else self._shape([r])[0]

    def close(self):
        pass


class Connection:
    def __init__(self, con):
        self.con = con

    def cursor(self, cursorclass=None):
        return _Cursor(self.con, cursorclass is not None and "Dict" in getattr(cursorclass, "__name__", ""))

    def commit(self):
        pass

    def close(self):
        self.con.close()


# ---------------------------------------------------------------- build
def build(data_dir, db_path=None):
    """Load every generated CSV into DuckDB and create the five views. Returns a Connection."""
    if db_path and os.path.exists(db_path):
        os.remove(db_path)
    con = duckdb.connect(db_path or ":memory:")
    con.execute("CREATE MACRO floor_int(x) AS CAST(floor(x) AS BIGINT)")
    for t in LOAD_ORDER:
        path = os.path.join(data_dir, f"{t}.csv").replace("'", "''")
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv('{path}', header=true, sample_size=-1)")
    for f in ("02_views.sql", "03_unified_fact_view.sql"):
        for st in _statements(os.path.join(HERE, "sql", f)):
            con.execute(translate(st.replace(DEFAULT_DB + ".", "")))
    return Connection(con)


def verify(conn, data_dir):
    """Row counts per table against the CSVs, and that every view returns rows."""
    problems = []
    for t in LOAD_ORDER:
        with open(os.path.join(data_dir, f"{t}.csv"), encoding="utf-8") as fh:
            n_csv = sum(1 for _ in fh) - 1
        n_db = conn.con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        if n_csv != n_db:
            problems.append(f"{t}: {n_db:,} rows loaded, {n_csv:,} in the CSV")
    for v in VIEWS:
        if not conn.con.execute(f"SELECT COUNT(*) FROM (SELECT * FROM {v} LIMIT 1)").fetchone()[0]:
            problems.append(f"{v} returned no rows")
    return problems


def export_views(conn, out_dir, formats=("csv", "parquet")):
    """Write each view to out_dir as CSV and/or Parquet. Returns [(view, rows, {format: bytes})]."""
    os.makedirs(out_dir, exist_ok=True)
    result = []
    for v in VIEWS:
        sizes = {}
        order = "ORDER BY fact_source, date_key" if v == "vw_fact_supply_chain" else ""
        for fmt in formats:
            path = os.path.join(out_dir, f"{v}.{fmt}")
            opts = "FORMAT CSV, HEADER, DATEFORMAT '%Y-%m-%d'" if fmt == "csv" else "FORMAT PARQUET, COMPRESSION ZSTD"
            conn.con.execute(f"COPY (SELECT * FROM {v} {order}) TO '{path.replace(chr(39), chr(39) * 2)}' ({opts})")
            sizes[fmt] = os.path.getsize(path)
        n = conn.con.execute(f"SELECT COUNT(*) FROM {v}").fetchone()[0]
        result.append((v, n, sizes))
    return result


def export_tables_parquet(conn, out_dir):
    """Parquet copies of the 14 tables (much smaller than the CSVs, and typed)."""
    os.makedirs(out_dir, exist_ok=True)
    for t in LOAD_ORDER:
        path = os.path.join(out_dir, f"{t}.parquet").replace("'", "''")
        conn.con.execute(f"COPY {t} TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
