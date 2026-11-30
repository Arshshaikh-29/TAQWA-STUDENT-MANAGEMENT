"""
Automated PostgreSQL backup utility for Taqwa Education Hub.
Creates compressed custom-format pg_dump archives and prunes backups older than BACKUP_RETENTION_DAYS.

Schedule via cron / Windows Task Scheduler / Render Cron Job:
  python scripts/backup_db.py
"""
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings


def run_backup() -> Path:
    settings = get_settings()
    backup_dir = Path(settings.BACKUP_DIR).resolve()
    backup_dir.mkdir(parents=True, exist_ok=True)

    pg_dump = shutil.which("pg_dump") or r"C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
    if not Path(pg_dump).exists() and shutil.which("pg_dump") is None:
        raise RuntimeError("pg_dump binary not found in PATH.")

    # Parse SQLAlchemy DATABASE_URL (postgresql+psycopg://user:pass@host:port/db)
    raw_url = settings.DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
    parsed = urlparse(raw_url)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    outfile = backup_dir / f"taqwa_backup_{timestamp}.dump"

    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password

    cmd = [
        pg_dump,
        "-h", parsed.hostname or "localhost",
        "-p", str(parsed.port or 5432),
        "-U", parsed.username or "postgres",
        "-Fc",
        "-f", str(outfile),
        parsed.path.lstrip("/"),
    ]
    subprocess.run(cmd, env=env, check=True)

    # Retention cleanup
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.BACKUP_RETENTION_DAYS)
    removed = 0
    for item in backup_dir.glob("taqwa_backup_*.dump"):
        mtime = datetime.fromtimestamp(item.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff:
            item.unlink(missing_ok=True)
            removed += 1

    print(f"Backup created: {outfile} ({outfile.stat().st_size} bytes). Pruned {removed} expired archive(s).")
    return outfile


if __name__ == "__main__":
    run_backup()
