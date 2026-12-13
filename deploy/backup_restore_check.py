"""Backup and restore check for the Docker Compose deployment (Stage 3 slice g). SYNTHETIC DATA.

  python deploy/backup_restore_check.py [--out deploy/backups] [--keep]

Run from the repository root with the stack up. It:
1. fingerprints every table of the live database (row count and an md5 of all rows in a fixed order);
2. backs it up with `pg_dump -Fc` as the owner role, written inside the database container and copied out with
   `docker compose cp` (a PowerShell `>` redirect would corrupt the binary file), and records its sha256;
3. fingerprints the live database again: if anything changed during the dump, the check stops (nothing to compare);
4. restores the copied file into a new, empty database on the same server with `pg_restore --single-transaction
   --exit-on-error`, and fingerprints it;
5. passes only if the same tables have the same row counts and the same hashes; then drops the restored database
   (unless --keep). The live database is only read.
No password is passed or printed: the commands run inside the database container as the owner role.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from datetime import datetime
from pathlib import Path

OWNER, DB, CHECK_DB = "washeej_owner", "washeej", "washeej_restore_check"
INNER = "/tmp/washeej_backup.dump"


def run(*args: str, stdin: str | None = None) -> str:
    r = subprocess.run(["docker", "compose", *args], input=stdin, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"FAIL docker compose {' '.join(args[:4])} ...: {r.stderr.strip()[-400:]}")
    return r.stdout


def psql(db: str, sql: str) -> str:
    return run("exec", "-T", "db", "psql", "-U", OWNER, "-d", db, "-v", "ON_ERROR_STOP=1", "-At", "-c", sql)


def fingerprint(db: str) -> dict[str, tuple[int, str]]:
    tables = [t for t in psql(db, "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1").split() if t]
    out = {}
    for t in tables:
        row = psql(db, f'SELECT count(*), coalesce(md5(string_agg(x::text, E\'\\n\' ORDER BY x::text)), \'empty\') FROM "{t}" x').strip()
        n, h = row.split("|")
        out[t] = (int(n), h)
    return out


def privileges(db: str) -> dict[str, str]:
    """What the application role may do on each table (S I U D), so a restore that loses the REVOKEs fails."""
    sql = ("SELECT tablename || ':' || concat_ws('', "
           "CASE WHEN has_table_privilege('washeej_app', 'public.' || tablename, 'SELECT') THEN 'S' END, "
           "CASE WHEN has_table_privilege('washeej_app', 'public.' || tablename, 'INSERT') THEN 'I' END, "
           "CASE WHEN has_table_privilege('washeej_app', 'public.' || tablename, 'UPDATE') THEN 'U' END, "
           "CASE WHEN has_table_privilege('washeej_app', 'public.' || tablename, 'DELETE') THEN 'D' END) "
           "FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")
    return dict(line.split(":", 1) for line in psql(db, sql).split() if line)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="deploy/backups")
    p.add_argument("--keep", action="store_true", help="keep the restored database for inspection")
    a = p.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"washeej_{datetime.now():%Y%m%d_%H%M%S}.dump"

    before = fingerprint(DB)
    print(f"live database: {len(before)} tables, {sum(n for n, _ in before.values())} rows")
    run("exec", "-T", "db", "pg_dump", "-U", OWNER, "-d", DB, "-Fc", "-f", INNER)
    run("cp", f"db:{INNER}", str(target))
    run("exec", "-T", "db", "rm", "-f", INNER)
    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"backup: {target} ({target.stat().st_size:,} bytes, sha256 {sha})")
    after = fingerprint(DB)
    if after != before:
        changed = sorted(t for t in before.keys() | after.keys() if before.get(t) != after.get(t))
        raise SystemExit(f"FAIL the live database changed during the backup ({changed}); run again when it is quiet")

    psql("postgres", f"DROP DATABASE IF EXISTS {CHECK_DB}")
    psql("postgres", f"CREATE DATABASE {CHECK_DB}")
    try:
        run("cp", str(target), f"db:{INNER}")
        run("exec", "-T", "db", "pg_restore", "-U", OWNER, "-d", CHECK_DB, "--single-transaction", "--exit-on-error", INNER)
        run("exec", "-T", "db", "rm", "-f", INNER)
        restored = fingerprint(CHECK_DB)
        restored_rights = privileges(CHECK_DB)
    finally:
        if not a.keep:
            psql("postgres", f"DROP DATABASE IF EXISTS {CHECK_DB}")

    live_rights = privileges(DB)
    ok = restored == before and restored_rights == live_rights
    for t in sorted(before.keys() | restored.keys()):
        b, r = before.get(t), restored.get(t)
        same = b == r and live_rights.get(t) == restored_rights.get(t)
        print(f"{'same' if same else 'DIFFERENT':9} {t:28} live {b[0] if b else '-':>6}  restored {r[0] if r else '-':>6}"
              f"  app rights live {live_rights.get(t, '-'):4} restored {restored_rights.get(t, '-')}")
    print(f"{'PASS' if ok else 'FAIL'}: {len(restored)} tables restored, row counts, row hashes and application-role "
          f"rights {'identical' if ok else 'differ'}; backup sha256 {sha}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
