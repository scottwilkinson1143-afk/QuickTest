#!/usr/bin/env python3
"""Meadowvale Grocers supply chain demo: one command to generate the data, load it into MySQL,
verify the load and regenerate every supporting document from the loaded database.

    pip install -r requirements.txt
    cp .env.example .env        # then fill in your MySQL details
    python build_all.py

Common options:
    --seed 42             generate a different variant (documents always match the data)
    --docs-only           skip generation and loading; rebuild documents from what is already in MySQL
    --skip-generate       reload existing CSVs from the output folder
    --yes                 do not ask before replacing an existing copy of the database
    --enable-local-infile try SET GLOBAL local_infile = 1 for a faster load (needs admin rights)
    --csv-only            no MySQL needed: build the views with DuckDB and write every table and view as
                          CSV and Parquet files (for students who load files into Qlik Cloud)

Settings come from .env (or environment variables): MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD,
MYSQL_DATABASE, MYSQL_SSL (auto | require | verify | disable), MYSQL_SSL_CA.
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(ROOT, "meadowvale")
sys.path.insert(0, ROOT)


def need(mod, pipname=None):
    try:
        __import__(mod)
    except ImportError:
        sys.exit(f"Missing Python package '{pipname or mod}'. Run:  pip install -r requirements.txt")


for m, p in [("numpy", None), ("pandas", None), ("pymysql", "PyMySQL"), ("reportlab", None)]:
    need(m, p)
if "--csv-only" in sys.argv:
    need("duckdb")
else:
    need("cryptography")

from meadowvale import db, figures, docs, question_bank, ml_ref  # noqa: E402


def read_env(path):
    vals = {}
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                vals[k.strip()] = v.strip().strip('"').strip("'")
    for k in list(os.environ):
        if k.startswith("MYSQL_"):
            vals[k] = os.environ[k]
    return vals


def generate(data_dir, seed):
    t = time.time()
    r = subprocess.run([sys.executable, os.path.join(PKG, "generate.py"), data_dir, "--seed", str(seed)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout[-2000:] + r.stderr[-3000:])
    r = subprocess.run([sys.executable, os.path.join(PKG, "build_ml.py"), data_dir], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout[-2000:] + r.stderr[-3000:])
    print("  " + r.stdout.strip().splitlines()[-1])
    json.dump({"seed": seed, "generated": dt.datetime.now().isoformat(timespec="seconds")},
              open(os.path.join(data_dir, "_build_info.json"), "w"))
    print(f"  done in {fmt_s(time.time() - t)}")
    return time.time() - t


def step(n, total, text):
    print(f"\n[{n}/{total}] {text}", flush=True)


def fmt_s(s):
    return f"{int(s) // 60}m{int(s) % 60:02d}s" if s >= 60 else f"{s:.0f}s"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=os.path.join(ROOT, ".env"))
    ap.add_argument("--seed", type=int, default=20261022)
    ap.add_argument("--database", help="override MYSQL_DATABASE")
    ap.add_argument("--out", default=os.path.join(ROOT, "output"))
    ap.add_argument("--skip-generate", action="store_true")
    ap.add_argument("--docs-only", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--enable-local-infile", action="store_true")
    ap.add_argument("--no-local-infile", action="store_true", help="always use INSERTs")
    ap.add_argument("--csv-only", action="store_true", help="no MySQL: build views with DuckDB, write CSV and Parquet files")
    a = ap.parse_args()
    if a.csv_only:
        return main_csv(a)

    env = read_env(a.env)
    missing = [k for k in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD") if not env.get(k)]
    if missing:
        sys.exit(f"Missing {', '.join(missing)}. Put them in {a.env} (see .env.example) or set environment variables.")
    cfg = db.Config(env["MYSQL_HOST"], env.get("MYSQL_PORT", 3306), env["MYSQL_USER"], env["MYSQL_PASSWORD"],
                    a.database or env.get("MYSQL_DATABASE", db.DEFAULT_DB), env.get("MYSQL_SSL", "auto"), env.get("MYSQL_SSL_CA"))
    out = os.path.abspath(a.out)
    data_dir = os.path.join(out, "data")
    os.makedirs(data_dir, exist_ok=True)
    gen = not (a.skip_generate or a.docs_only)
    load = not a.docs_only
    total = 1 + gen + (3 if load else 0) + 2
    n = 0
    t0 = time.time()
    timings = {}

    # ---------------------------------------------------------------- 1. connection
    n += 1; step(n, total, f"Checking MySQL at {cfg.host}:{cfg.port}")
    try:
        info = db.describe_server(cfg)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"  Could not connect: {e}\n  Check the host, port, user and password, that the VM firewall / Azure NSG allows "
                 f"port {cfg.port} from this machine, and that MySQL's bind-address is not 127.0.0.1.")
    print(f"  MySQL {info['version']}; connection {'encrypted (' + info['cipher'] + ')' if info['tls'] else 'NOT encrypted'}; "
          f"local_infile {'ON' if info['local_infile'] else 'OFF'}; max_allowed_packet {info['max_allowed_packet'] // 1048576} MB")
    import re as _re
    vm = _re.match(r"(\d+)\.(\d+)\.(\d+)", info["version"])
    ver = tuple(int(x) for x in vm.groups()) if vm else (8, 0, 0)
    if "mariadb" not in info["version"].lower() and ver < (5, 7, 7):
        sys.exit(f"  MySQL {info['version']} is too old; 5.7.7 or later is required.")
    if "mariadb" not in info["version"].lower() and ver < (8, 0, 0):
        print("  MySQL 5.7 detected: supported. (5.7 reached end of life in Oct 2023; consider upgrading the VM to 8.0 when convenient.)")
    if not info["tls"]:
        print("  Warning: the connection is not encrypted. Enable TLS on the server or set MYSQL_SSL=require to insist on it.")

    # ---------------------------------------------------------------- 2. generate
    if gen:
        n += 1; step(n, total, f"Generating data (seed {a.seed})")
        timings["generate"] = generate(data_dir, a.seed)
    elif not os.path.exists(os.path.join(data_dir, "fact_store_day.csv")) and load:
        sys.exit(f"No data in {data_dir}; run without --skip-generate first.")

    # ---------------------------------------------------------------- 3-5. load and verify
    if load:
        n += 1; step(n, total, f"Preparing database `{cfg.database}`")
        exists, rows = db.existing_rows(cfg)
        if exists and not a.yes:
            ans = input(f"  `{cfg.database}` already exists with {rows:,} store-day rows. Replace it? [y/N] ").strip().lower()
            if ans not in ("y", "yes"):
                sys.exit("  Stopped; nothing changed.")
        db.create_schema(cfg)
        print("  tables created")
        use_infile = info["local_infile"] and not a.no_local_infile
        if not use_infile and a.enable_local_infile and not a.no_local_infile:
            use_infile = db.try_enable_local_infile(cfg)
            if use_infile:
                print("  local_infile enabled on the server for this load (SET GLOBAL; reverts on restart)")
        print(f"  load method: {'LOAD DATA LOCAL INFILE' if use_infile else 'multi-row INSERT'}")

        n += 1; step(n, total, "Loading data")
        timings["load"] = db.load_all(cfg, data_dir, use_infile)
        db.create_views(cfg)
        print(f"  views created; load took {fmt_s(timings['load'])}")

        n += 1; step(n, total, "Verifying the load against the source files")
        problems = db.verify(cfg, data_dir)
        if problems:
            print("  PROBLEMS:\n   - " + "\n   - ".join(problems))
            sys.exit("  Load verification failed; documents not regenerated.")
        print("  row counts and totals match for all 14 tables; 5 views present")

    # ---------------------------------------------------------------- 6. figures and checks
    n += 1; step(n, total, "Computing figures from the database")
    t = time.time()
    conn = db.connect(cfg, cfg.database)
    F = figures.compute(conn)
    ok = sum(1 for _, p in F["checks"] if p)
    print(f"  storyline checks: {ok}/{len(F['checks'])} passed")
    for desc, p in F["checks"]:
        if not p:
            print(f"   ! {desc}: NOT shown by this seed (documents adapt, but this story is weaker; try another --seed)")
    F["ml"] = ml_ref.run(data_dir) if os.path.exists(os.path.join(data_dir, "ml_stockout_training.csv")) else None
    print("  reference stockout model: " + (f"AUC {F['ml']['auc']:.2f}, top risk {F['ml']['top_products'][0]}" if F["ml"]
                                             else "skipped (pip install scikit-learn to include it)"))
    timings["figures"] = time.time() - t

    # ---------------------------------------------------------------- 7. documents
    n += 1; step(n, total, "Writing documents")
    qvs = open(os.path.join(PKG, "qlik", "load_script_mysql.template.qvs"), encoding="utf-8").read().replace(db.DEFAULT_DB, cfg.database)
    write_documents(F, conn, out, a, qvs, "load_script_mysql.qvs",
                    f"loaded into `{cfg.database}` on {cfg.host} (MySQL {info['version']})")
    print(f"\nDone in {fmt_s(time.time() - t0)}. Output: {out}")


def write_documents(F, conn, out, a, qvs, qvs_name, source_text, extra_qlik=None):
    kb_dir = os.path.join(out, "knowledge_base")
    if os.path.isdir(kb_dir):
        shutil.rmtree(kb_dir)
    os.makedirs(kb_dir)
    nd = docs.build(F, kb_dir)
    nq = question_bank.run(conn, out, F)
    conn.close()
    qdir = os.path.join(out, "qlik")
    os.makedirs(qdir, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(PKG, "qlik", "build_master_items.py"), qdir], check=True, capture_output=True)
    open(os.path.join(qdir, qvs_name), "w", encoding="utf-8").write(qvs)
    for name, text in (extra_qlik or {}).items():
        open(os.path.join(qdir, name), "w", encoding="utf-8").write(text)
    write_setup(F, os.path.join(qdir, "QLIK_SETUP.md"))
    write_summary(F, a, out, source_text)
    print(f"  {nd} knowledge-base PDFs, question bank ({nq} questions), Qlik script, master items, setup guide, DATASET_SUMMARY.md")


def files_load_script(mysql_qvs):
    """The MySQL load script, rewritten to read the Parquet files instead of a database connection."""
    import re
    s = mysql_qvs.replace("// Source: MySQL database " + db.DEFAULT_DB, "// Source: Parquet files from build_all.py --csv-only")
    s = re.sub(r"// Change this to the name of your MySQL data connection.*\nLIB CONNECT TO '[^']*';",
               "// Folder holding the Parquet files from output/parquet. In Qlik Cloud, upload them to a space and use\n"
               "// 'lib://<Space name>:DataFiles/' (or 'lib://DataFiles/' for your personal space).\n"
               "SET vDataPath = 'lib://DataFiles/';", s)
    s = re.sub(r"SQL SELECT[^;]*?FROM " + db.DEFAULT_DB + r"\.(\w+)[^;]*;",
               lambda m: f"LOAD * FROM [$(vDataPath){m.group(1)}.parquet] (parquet);", s, flags=re.S)
    if "SQL SELECT" in s or "LIB CONNECT" in s:
        raise RuntimeError("load script still contains SQL after conversion")
    return s


def main_csv(a):
    from meadowvale import duck
    out = os.path.abspath(a.out)
    data_dir = os.path.join(out, "data")
    pq_dir = os.path.join(out, "parquet")
    os.makedirs(data_dir, exist_ok=True)
    gen = not (a.skip_generate or a.docs_only)
    total = gen + 4
    n = 0
    t0 = time.time()
    print("CSV-only build: no MySQL needed. Views are built with DuckDB inside Python.")

    if gen:
        n += 1; step(n, total, f"Generating data (seed {a.seed})")
        generate(data_dir, a.seed)
    elif not os.path.exists(os.path.join(data_dir, "fact_store_day.csv")):
        sys.exit(f"No data in {data_dir}; run without --skip-generate first.")

    n += 1; step(n, total, "Building the views with DuckDB")
    t = time.time()
    conn = duck.build(data_dir)
    problems = duck.verify(conn, data_dir)
    if problems:
        print("  PROBLEMS:\n   - " + "\n   - ".join(problems))
        sys.exit("  Verification failed; documents not regenerated.")
    print(f"  14 tables loaded and 5 views created in {fmt_s(time.time() - t)}")

    n += 1; step(n, total, "Writing the views and Parquet files")
    t = time.time()
    views = duck.export_views(conn, data_dir, formats=("csv",))
    duck.export_tables_parquet(conn, pq_dir)
    duck.export_views(conn, pq_dir, formats=("parquet",))
    for v, rows, sizes in views:
        pq = os.path.getsize(os.path.join(pq_dir, f"{v}.parquet"))
        print(f"  {v}: {rows:,} rows ({sizes['csv'] / 1048576:.0f} MB CSV, {pq / 1048576:.1f} MB Parquet)")
    print(f"  done in {fmt_s(time.time() - t)}")

    n += 1; step(n, total, "Computing figures")
    F = figures.compute(conn)
    ok = sum(1 for _, p in F["checks"] if p)
    print(f"  storyline checks: {ok}/{len(F['checks'])} passed")
    for desc, p in F["checks"]:
        if not p:
            print(f"   ! {desc}: NOT shown by this seed (documents adapt, but this story is weaker; try another --seed)")
    F["ml"] = ml_ref.run(data_dir) if os.path.exists(os.path.join(data_dir, "ml_stockout_training.csv")) else None
    print("  reference stockout model: " + (f"AUC {F['ml']['auc']:.2f}, top risk {F['ml']['top_products'][0]}" if F["ml"]
                                             else "skipped (pip install scikit-learn to include it)"))

    n += 1; step(n, total, "Writing documents")
    mysql_qvs = open(os.path.join(PKG, "qlik", "load_script_mysql.template.qvs"), encoding="utf-8").read()
    write_documents(F, conn, out, a, files_load_script(mysql_qvs), "load_script_files.qvs",
                    "as CSV and Parquet files (no database; views built with DuckDB)",
                    extra_qlik={"load_script_mysql.qvs": mysql_qvs})
    print(f"\nDone in {fmt_s(time.time() - t0)}. Output: {out}")
    print(f"  Tables and views as CSV: {data_dir}")
    print(f"  Tables and views as Parquet (smaller, typed; best for Qlik Cloud): {pq_dir}")


def write_setup(F, path):
    from meadowvale.docs import gbp, pct
    ml = F.get("ml")
    if ml:
        train = (f"A reference gradient-boosting model reaches an AUC of about {ml['auc']:.2f} on a time-based holdout "
                 f"(April to September 2026). Its main drivers: {', '.join(ml['drivers'])}.")
        score = (f"Expect {', '.join(ml['top_products'][:3])} to score highest, and Express stores about "
                 f"{ml['express_vs_large']:.1f} times higher than Large stores.")
        pos = pct(ml["positive_rate"])
    else:
        train = "Expect a moderate AUC (around 0.7); store format, DC days of cover and promotions are typically the main drivers."
        score = "The Souss Valley lines (raspberries, blackberries, baby plum tomatoes) should score highest."
        pos = "25%"
    s = open(os.path.join(PKG, "qlik", "QLIK_SETUP.template.md"), encoding="utf-8").read()
    for k, v in {"EV06_STORES": str(F["ev06_stores"]), "EV06_LOST": gbp(F["ev06_lost"]), "EV06_FIRST": str(F["ev06_first_day"]),
                 "ML_POS": pos, "ML_TRAIN": train, "ML_SCORE": score}.items():
        s = s.replace("{{" + k + "}}", v)
    open(path, "w", encoding="utf-8").write(s)


def write_summary(F, a, out, source_text):
    from meadowvale.docs import gbp, pct
    seed = a.seed
    bi = os.path.join(out, "data", "_build_info.json")
    if os.path.exists(bi):
        seed = json.load(open(bi)).get("seed", seed)
    ev02 = "; ".join(f"{k} {pct(v)}" for k, v, _ in F["ev02_dc"])
    L = F["lean"]
    rows = [
        ("North DC WMS cyber incident", "17-21 Nov 2025", f"North availability {pct(F['ev01_avail_prior'])} to {pct(F['ev01_avail_during'])}; {gbp(F['ev01_lost'])} lost ({gbp(F['ev01_lost_recovery'])} with recovery); {gbp(F['ev01_dc_waste'])} DC write-offs; {F['ev01_rejected_lines']} supplier lines turned away"),
        ("Iberian freight disruption", "9-29 Mar 2026", f"Spanish case fill {pct(F['ev02_fill_before'])} to {pct(F['ev02_fill_during'])}; availability by DC: {ev02}"),
        ("Big Pot Yoghurt Fortnight", "4-17 May 2026", f"availability {pct(F['ev03_avail'])}; {gbp(F['ev03_lost'])} lost; forecast {abs(100 * F['ev03_bias']):.0f}% below demand"),
        ("July 2026 heatwave", "13-22 Jul 2026", "lost sales by region: " + "; ".join(f"{k} {gbp(l)}" for k, l, _ in F["ev04_region"])),
        ("Souss Valley labour shortage", "18 Sep 2026, ongoing", "; ".join(f"{k} {pct(v)}" for k, v, _ in F["ev05_prod"])),
        ("Midlands DC WMS upgrade (what-if)", "12-14 Oct 2026, planned", f"{F['ev06_stores']}/{F['ev06_stores_total']} stores at risk; about {gbp(F['ev06_lost'])} lost over 3 days"),
    ]
    with open(os.path.join(out, "DATASET_SUMMARY.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Meadowvale Grocers - dataset summary\n\nBuilt {dt.datetime.now():%d %b %Y %H:%M} with seed {seed}, "
                 f"{source_text}. Data to {F['data_end']}.\n\n")
        fh.write("## Headline (last 12 months)\n\n")
        fh.write(f"- Sales {gbp(F['sales_l12'])}; availability {pct(F['avail_l12'])}; lost sales {gbp(F['lost_l12'])} ({pct(F['lost_pct_l12'])} of potential sales)\n")
        fh.write("- Availability by format: " + "; ".join(f"{k} {pct(v)}" for k, v in sorted(F["avail_format"].items(), key=lambda x: x[1])) + "\n")
        fh.write("- Waste % of sales: " + "; ".join(f"{k} {pct(v)}" for k, v in F["waste_pct"].items()) + "\n")
        fh.write("- Lowest supplier OTIF: " + "; ".join(f"{k} {pct(o)} vs {t * 100:.0f}%" for k, o, t in F["otif_l12"][:3]) + "\n")
        fh.write(f"- South DC lean policy: imported availability {pct(L.get(('South DC', 2025), 0))} (2025) to {pct(L.get(('South DC', 2026), 0))} (2026, Jan-Sep)\n\n")
        fh.write("## Events\n\n| Event | When | What the data shows |\n|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r[0]} | {r[1]} | {r[2]} |\n")
        fh.write("\n## Storyline checks\n\n")
        for d, p in F["checks"]:
            fh.write(f"- {'PASS' if p else 'FAIL'}: {d}\n")
        ml = F.get("ml")
        if ml:
            fh.write(f"\n## Reference stockout model\n\nHoldout AUC {ml['auc']:.2f}. Top risks for the scoring week: "
                     + "; ".join(f"{k} ({v:.2f})" for k, v in zip(ml["top_products"], ml["top_scores"]))
                     + f". Express stores score {ml['express_vs_large']:.1f}x Large stores. Drivers: {', '.join(ml['drivers'])}.\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrupted.")
