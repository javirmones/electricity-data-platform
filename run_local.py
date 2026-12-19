"""Run the whole pipeline locally against a throwaway Postgres (no Docker needed)."""
import os
import subprocess
import sys
from pathlib import Path

import pgserver

ROOT = Path(__file__).parent
server = pgserver.get_server(ROOT / ".local_pg")
uri = server.get_uri()  # postgresql://postgres:@/postgres?host=<socket dir>
socket_dir = uri.split("host=")[1]
dbt = str(Path(sys.executable).parent / "dbt")
env = {**os.environ, "PGHOST": socket_dir, "PGUSER": "postgres", "PGDATABASE": "postgres", "DBT_BIN": dbt}
project = ["--project-dir", str(ROOT / "dbt"), "--profiles-dir", str(ROOT / "dbt")]

commands = [[sys.executable, "-m", "ingestion.prices"], [dbt, "build", *project],
            [sys.executable, "-m", "monitoring.checks"]]
if len(sys.argv) > 1 and sys.argv[1] == "checks":
    commands = commands[-1:]
for command in commands:
    code = subprocess.run(command, cwd=ROOT, env=env).returncode
    if code:
        sys.exit(code)
