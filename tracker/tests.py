from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from .logic import sync, score
from .models import *

@override_settings(ALLOWED_HOSTS=["testserver"])
class CoreTests(TestCase):
    def setUp(self):
        p = patch("tracker.backup.daily_backup"); p.start(); self.addCleanup(p.stop)
    def test_miss_correct_and_pages(self):
        today = timezone.localdate(); y = today - timedelta(1)
        Activity.objects.update(start=y); sync()
        a = Activity.objects.first()
        e = Entry.objects.get(activity=a, date=y)
        self.assertEqual((e.status, e.original), ("A", "A"))
        self.assertFalse(Entry.objects.filter(date__gte=today).exists())
        self.client.post(f"/day/{y}/", {"set": f"{a.id}:C", f"details{a.id}": "late"})
        e.refresh_from_db()
        self.assertEqual((e.status, e.original, e.corrections.get().reason), ("C", "A", "late"))
        self.client.post(f"/day/{today+timedelta(1)}/", {"set": f"{a.id}:C"})
        self.assertFalse(Entry.objects.filter(date__gt=today).exists())
        self.client.post(f"/day/{today}/", {"journal_save": "", "journal": "hello"})
        self.assertEqual(Day.objects.get().journal, "hello")
        for url in ["/", "/year/?year=2028", "/year/?view=heat", "/stats/?month=1", "/history/?q=hello",
                    "/goals/new/", "/notes/", "/activities/", "/export/json/", "/export/entries/", "/export/journal/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_score_and_photo(self):
        self.assertEqual(score(list("CCCCM")), ("l3", 80))
        today = timezone.localdate()
        png = SimpleUploadedFile("a.png", b"\x89PNG123")
        self.client.post(f"/photos/add/{today}/", {"image": png, "tag": "physique"})
        p = Photo.objects.get()
        for url in [f"/photos/{p.id}/", "/photos/", "/history/", "/", "/year/", "/stats/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
