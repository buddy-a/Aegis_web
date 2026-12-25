"""Database backups. SQLite is copied with SQLite\'s own backup API, so the copy is consistent.
PostgreSQL uses pg_dump, which must be installed on the machine that runs the backup.
"""
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path


def sqlite_file_from_url(url: str) -> str | None:
    prefix = "sqlite:///"
    return url[len(prefix):] if url.startswith(prefix) else None


def table_counts(path: str) -> dict[str, int]:
    with closing(sqlite3.connect(path)) as conn:
        names = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {n: conn.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}


def backup_sqlite(src: str, dst: str) -> None:
    with closing(sqlite3.connect(src)) as source, closing(sqlite3.connect(dst)) as target:
        source.backup(target)


def verify_sqlite_backup(src: str, dst: str) -> bool:
    """True only if the backup has the same tables and the same row counts as the source."""
    return table_counts(src) == table_counts(dst)


def backup_postgres(url: str, dst: str) -> None:
    plain = url.replace("postgresql+psycopg2://", "postgresql://", 1)
    if shutil.which("pg_dump") is None:
        raise RuntimeError("pg_dump is not installed on this machine")
    subprocess.run(["pg_dump", "--no-owner", "--file", dst, plain], check=True)
