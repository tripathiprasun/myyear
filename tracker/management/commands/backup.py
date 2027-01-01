from django.core.management.base import BaseCommand
from tracker.backup import make_backup

class Command(BaseCommand):
    help = "Save a copy of the database into backups/"
    def handle(self, *args, **options):
        self.stdout.write(f"Saved {make_backup()}")
