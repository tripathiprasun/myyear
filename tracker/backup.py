import sqlite3
from contextlib import closing
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.utils import timezone

def copy_db(source, target):
    """Consistent copy using SQLite's own backup API."""
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)

def make_backup(prefix="backup"):
    settings.BACKUP_DIR.mkdir(exist_ok=True)
    path = settings.BACKUP_DIR / f"{prefix}-{timezone.localtime():%Y%m%d-%H%M%S-%f}.sqlite3"
    copy_db(connection.settings_dict["NAME"], path)
    return path

def daily_backup():
    today = f"{timezone.localdate():%Y%m%d}"
    if not list(settings.BACKUP_DIR.glob(f"auto-{today}-*.sqlite3")):
        make_backup("auto")
        for old in sorted(settings.BACKUP_DIR.glob("auto-*.sqlite3"))[:-14]:
            old.unlink()

def restore(path):  # older backups are upgraded afterwards
    with closing(sqlite3.connect(path)) as db:
        ok = db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    needed = {"tracker_activity", "tracker_entry", "tracker_correction", "tracker_day", "tracker_note", "tracker_goal"}
    if not ok or not needed <= tables:
        raise ValueError("not a tracker backup")
    make_backup("before-restore")
    connection.close()
    copy_db(path, connection.settings_dict["NAME"])
    call_command("migrate", verbosity=0)
