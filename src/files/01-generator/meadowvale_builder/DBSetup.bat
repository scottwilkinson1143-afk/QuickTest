@echo off
REM Meadowvale builder - MySQL settings for this Command Prompt window.
REM 1. Replace the values below with your own MySQL details.
REM 2. Run DBSetup.bat, then run "python build_all.py" in the SAME window.
REM    (Alternatively, copy .env.example to .env and fill that in instead.)
REM Never share a copy of this file that contains your real password.

SET "MYSQL_HOST=your-mysql-host"
SET "MYSQL_PORT=3306"
SET "MYSQL_USER=your-username"
SET "MYSQL_PASSWORD=your-password"
SET "MYSQL_DATABASE=meadowvale_supply_chain"

REM MYSQL_SSL: auto = use TLS if the server offers it (no certificate check, suits MySQL self-signed certs), else plain
REM            require = TLS only; verify = TLS with certificate check (set MYSQL_SSL_CA); disable = plain TCP
SET "MYSQL_SSL=auto"
REM SET "MYSQL_SSL_CA=C:\path\to\ca.pem"

echo MySQL settings loaded for %MYSQL_HOST%:%MYSQL_PORT% (database %MYSQL_DATABASE%).
echo Now run: python build_all.py
