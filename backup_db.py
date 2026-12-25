"""Back up the database into backend/backups/. Run from the backend folder:

    python scripts/backup_db.py

SQLite: copies the file and checks every table's row count against the copy.
PostgreSQL: runs pg_dump. Restore a dump with: psql "$DATABASE_URL" < backups/<file>.sql
Test a restore on a copy before you need it.
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app.backup import backup_postgres, backup_sqlite, sqlite_file_from_url, verify_sqlite_backup  # noqa: E402


def main() -> int:
    url = os.environ.get("DATABASE_URL", "sqlite:///./aegis.db")
    out_dir = BACKEND / "backups"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    src = sqlite_file_from_url(url)
    if src is not None:
        dst = str(out_dir / f"aegis-{stamp}.db")
        backup_sqlite(src, dst)
        if not verify_sqlite_backup(src, dst):
            print("FAILED: the copy does not match the source. Keep the old backup.")
            return 1
        print(f"OK: {dst} (verified row counts)")
        return 0

    dst = str(out_dir / f"aegis-{stamp}.sql")
    backup_postgres(url, dst)
    print(f"OK: {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
