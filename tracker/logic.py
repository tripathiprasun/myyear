from datetime import date, timedelta
from django.db import transaction
from django.utils import timezone
from .models import Activity, Entry, Correction

DONE, MISSED = ("C",), ("M","A")

@transaction.atomic
def sync():
    """Close every past day: create absent entries and turn pending into auto-missed."""
    today = timezone.localdate()
    for a in Activity.objects.filter(active=True):
        have = set(Entry.objects.filter(activity=a, date__gte=a.start).values_list("date", flat=True))
        Entry.objects.bulk_create([Entry(activity=a, date=d) for i in range((today - a.start).days)
                                   if (d := a.start + timedelta(i)) not in have])
    past = Entry.objects.filter(date__lt=today)
    past.filter(status="P").update(status="A")
    for code in "CMAN":
        past.filter(original="", status=code).update(original=code)

def set_status(entry, status, reason=""):
    if entry.date > timezone.localdate() or status == entry.status:
        return
    if entry.date < timezone.localdate():
        Correction.objects.create(entry=entry, old=entry.status, new=status, reason=reason)
    entry.status = status

GOOD_DAY = 60  # percent needed to keep a streak

def score(codes):
    """(colour class, percent done). N/A items do not count."""
    done = codes.count("C")
    if not done + codes.count("M") + codes.count("A"):
        return ("pending" if "P" in codes else "grey"), 0
    pct = round(done * 100 / (len(codes) - codes.count("N")))
    return ("l0" if not pct else "l1" if pct < 40 else "l2" if pct < 70 else "l3" if pct < 100 else "l4"), pct

def streak_colour(codes, today):
    cls, pct = score(codes)
    if cls == "grey": return "grey"
    if pct >= GOOD_DAY: return "green"
    return "yellow" if cls == "pending" or (today and "P" in codes) else "red"

def rate(codes):
    done = sum(c in DONE for c in codes)
    total = done + sum(c in MISSED for c in codes)
    return round(done * 100 / total) if total else 0

def streaks(statuses, today):
    """statuses: {date: colour}. Grey days are neutral; today still pending does not break."""
    best = run = 0
    if statuses:
        d = min(statuses)
        while d <= today:
            s = statuses.get(d, "grey")
            if s == "green": run += 1; best = max(best, run)
            elif s == "red" or (s == "yellow" and d < today): run = 0
            d += timedelta(1)
    return run, best
