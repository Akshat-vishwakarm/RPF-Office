# Stop local portable PostgreSQL 17.4 cluster if running
$PgBin = "C:\Users\Akshat\.local\tools\pgsql\bin"
$PgData = "C:\Users\Akshat\.local\pgdata"

if (Test-Path "$PgBin\pg_ctl.exe") {
    & "$PgBin\pg_ctl.exe" -D $PgData stop -m fast
}
