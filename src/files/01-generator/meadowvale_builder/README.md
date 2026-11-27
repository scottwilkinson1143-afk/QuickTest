# Meadowvale Grocers supply chain demo: one-command build

`build_all.py` generates the dataset, loads it into your MySQL server over the internet, verifies the load, and regenerates every supporting document from what is actually in the database. Because the documents are written from the loaded data, they always match it, whatever seed you use.

```
pip install -r requirements.txt
cp .env.example .env          # fill in your MySQL details
python build_all.py
```

A full run takes about 5 minutes on a fast link. Most of that is uploading about 200 MB of rows, so a slower upload connection mainly stretches the load step.

## No MySQL? Build files instead (`--csv-only`)

For students, or anyone who wants files to load straight into Qlik Cloud:

```
pip install -r requirements.txt
python build_all.py --csv-only
```

No database and no `.env` are needed. The views are built with DuckDB, a database library that runs inside Python. A run takes about 2½ minutes and writes:

| Folder | Contents |
|---|---|
| `output/data/` | The 14 tables and the 5 views as CSV (about 1.1 GB in total; `vw_fact_supply_chain.csv` is about 315 MB) |
| `output/parquet/` | The same 19 tables and views as Parquet: about 100 MB in total, typed, and much quicker to upload. **Recommended for Qlik Cloud** |
| `output/knowledge_base/`, `question_bank.*`, `DATASET_SUMMARY.md` | The same documents as the MySQL build, written from the same figures |
| `output/qlik/load_script_files.qvs` | The Qlik load script for the **files-only** option, reading the Parquet files instead of a MySQL connection. Upload the files to a space and set `vDataPath` at the top of the script. `load_script_mysql.qvs`, the **SQL** version, is written alongside it |

Using the same seed, the CSV-only build produces the same data as the MySQL build. Its five views have the same columns and the same column totals. Two documented figures differ by 0.1 point (North DC outage availability 30.5% rather than 30.4%; South heatwave availability 88.2% rather than 88.1%), and the Midlands what-if differs by £1, because MySQL rounds intermediate divisions to 4 decimal places. The CSV-only figures match what Qlik calculates.

`--seed`, `--skip-generate` and `--out` work as usual with `--csv-only`.

## What it does

| Step | What happens |
|---|---|
| 1. Connect | Connects to MySQL and reports the server version, whether TLS is on, and whether `local_infile` is enabled |
| 2. Generate | Simulates 2 years of daily store, DC and supplier data plus the stockout ML datasets (about 1 minute) |
| 3. Prepare | Asks before replacing an existing copy of the database, then creates the tables |
| 4. Load | Uses `LOAD DATA LOCAL INFILE` if allowed; otherwise uses multi-row INSERTs sized to the server's `max_allowed_packet`. Shows progress and ETA |
| 5. Verify | Reconciles row counts and column totals for all 14 tables against the generated files; stops if anything differs |
| 6. Figures | Computes every figure the documents quote from the database, and runs 12 storyline checks |
| 7. Documents | Writes the outputs listed below |

Step 4 also creates the five views: `vw_store_day_enriched`, `vw_current_stock_position`, `vw_supplier_otif_monthly`, `vw_event_impact_by_dc` and `vw_fact_supply_chain` (store, DC and purchase-order rows stacked into one fact table with shared keys, as the Qlik load script does; use it as the fact table for data products).

Step 7 writes:

- 9 knowledge-base PDFs (plus Markdown) for Qlik Answers
- the question bank with expected answers
- the Qlik load script, master items and setup guide
- `DATASET_SUMMARY.md`

Everything lands in `output/`.

## Adding just the unified fact view

To create only `vw_fact_supply_chain` on an existing database (no reload), run:

```
python create_unified_view.py              # uses .env; add --skip-check to skip the 30-second reconciliation
```

## Options

| Option | Use |
|---|---|
| `--csv-only` | No MySQL: build the views with DuckDB and write CSV and Parquet files (see above) |
| `--seed 42` | Generate a different variant; the documents follow the new numbers |
| `--docs-only` | Rebuild documents from what is already in MySQL (about 1 minute) |
| `--skip-generate` | Reload the existing CSVs in `output/data` |
| `--database name` | Load into another database (overrides `MYSQL_DATABASE`), e.g. to keep two variants side by side |
| `--yes` | Replace an existing copy without asking |
| `--enable-local-infile` | Try `SET GLOBAL local_infile = 1` for the faster bulk load. Needs an admin account; falls back to INSERTs if refused |
| `--no-local-infile` | Always use INSERTs |
| `--env path` / `--out dir` | Use another settings file or output folder |

## Settings (.env)

```
MYSQL_HOST=your-vm-name.uksouth.cloudapp.azure.com
MYSQL_PORT=3306
MYSQL_USER=meadowvale_loader
MYSQL_PASSWORD=...
MYSQL_DATABASE=meadowvale_supply_chain
MYSQL_SSL=auto
```

Environment variables with the same names override the file. `MYSQL_SSL` options:

- `auto` (default): uses TLS whenever the server offers it, which MySQL 8 does out of the box with a self-signed certificate.
- `require`: refuses to connect without TLS.
- `verify`: checks the certificate against `MYSQL_SSL_CA`.
- `disable`: plain TCP.

Keep `.env` out of source control.

## Recommended MySQL setup on the Azure VM

Run once as an admin user:

```sql
-- account used by build_all.py (full rights on this database only)
CREATE USER 'meadowvale_loader'@'%' IDENTIFIED BY 'a-strong-password';
GRANT ALL PRIVILEGES ON meadowvale_supply_chain.* TO 'meadowvale_loader'@'%';

-- read-only account for the Qlik Cloud data connection
CREATE USER 'qlik_reader'@'%' IDENTIFIED BY 'another-strong-password';
GRANT SELECT, SHOW VIEW ON meadowvale_supply_chain.* TO 'qlik_reader'@'%';

-- optional: allow the faster bulk load permanently
SET PERSIST local_infile = 1;   -- MySQL 8.0 (on 5.7 it is usually on already; otherwise set local_infile=1 in mysqld.cnf)
```

The account needs rights on any other database name you use with `--database`. For an internet-facing server:

- Restrict the Azure NSG rule for port 3306 to your own IP and Qlik Cloud's outbound IPs.
- Consider `require_secure_transport = ON` in `mysqld.cnf` so plain-text connections are refused.

## Requirements

- Python 3.9+ on Windows, macOS or Linux. The packages are in `requirements.txt`:
  - `cryptography` is needed for MySQL 8's default `caching_sha2_password` login.
  - `duckdb` is needed only for `--csv-only`.
  - `scikit-learn` is optional; it adds reference stockout-model figures to the summary and setup guide.
- MySQL 5.7.7 or later, including 8.0 (MariaDB 10.6+ also works). Not needed with `--csv-only`.

## Tested

| Scenario | Result |
|---|---|
| Server | MySQL 8.0.46 with fresh-install defaults: TLS on (self-signed certificate), `local_infile` off, `caching_sha2_password`, `ONLY_FULL_GROUP_BY` |
| INSERT path | Full build with seed 20261022 in 4m35s |
| Bulk path | `LOAD DATA` with `--enable-local-infile`; load 53s, total 2m18s |
| Second seed | Seed 42 into a second database, using a user with rights only on that database; all checks passed and the documents adapted |
| Error handling | Overwrite prompt, refused `local_infile` and wrong password all give clear messages |
| CSV-only | Full build with seed 20261022 in 2m17s, no MySQL. The 70 document figures and 5 views were compared with the MySQL build: data files identical; view columns and totals match |

## Package layout

```
build_all.py              entry point
requirements.txt, .env.example
meadowvale/               generator, loader, figures, document templates, question bank, SQL, Qlik templates
sample_output/            documents from the default seed, for reference (data CSVs are regenerated)
```
