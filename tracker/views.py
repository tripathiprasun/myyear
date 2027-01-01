import calendar, csv, json, sqlite3, tempfile
from datetime import date, timedelta
from pathlib import Path
from django import forms
from django.contrib import messages
from django.core import serializers
from django.db.models import Q
from django.http import FileResponse, HttpResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from . import backup
from .logic import sync, set_status, score, streak_colour, rate, streaks, DONE, MISSED
from .models import *

def parse(value, default):
    try:
        d = date.fromisoformat(value or "")
        return d if 2000 <= d.year <= 2100 else default
    except ValueError:
        return default

def year_of(request):
    y = request.GET.get("year", "")
    return int(y) if y.isdecimal() and 2000 <= int(y) <= 2100 else max(2027, timezone.localdate().year)

def by_date(qs):
    out = {}
    for d, s in qs.values_list("date", "status"):
        out.setdefault(d, []).append(s)
    return out

DayForm = forms.modelform_factory(Day, fields=[k for k, _ in JOURNAL],
    widgets={k: forms.Textarea(attrs={"rows": 3}) for k, _ in JOURNAL})

def day(request, day=None):
    backup.daily_backup(); sync()
    today = timezone.localdate()
    d = parse(day, today)
    record = Day.objects.filter(date=d).first() or Day(date=d)
    saved = {e.activity_id: e for e in Entry.objects.filter(date=d)}
    acts = Activity.objects.filter(Q(active=True, removed=False) | Q(id__in=saved)).order_by("id")
    entries = [saved.get(a.id) or Entry(activity=a, date=d) for a in acts]
    form = DayForm(request.POST if "journal_save" in request.POST else None, instance=record)
    if request.method == "POST":
        if "journal_save" in request.POST:
            if form.is_valid(): form.save()
        elif d <= today:
            target, _, code = request.POST.get("set", "").partition(":")
            for e in entries:
                e.details = request.POST.get(f"details{e.activity_id}", e.details).strip()
                if target == str(e.activity_id) and code in "CMNP" and len(code) == 1:
                    # clicking the selected state again clears it (today only)
                    set_status(e, "P" if code == e.status and d == today else code, e.details)
                if e.pk or e.status != "P" or (e.details and d == today): e.save()
        messages.success(request, "Saved.")
        return redirect("day", d.isoformat())
    return render(request, "day.html", {
        "d": d, "prev": d - timedelta(1), "next": d + timedelta(1), "today": today, "future": d > today,
        "entries": entries, "form": form, "score": score([e.status for e in entries] if saved or d == today else []),
        "done": sum(e.status == "C" for e in entries), "total": sum(e.status != "N" for e in entries),
        "photos": Photo.objects.filter(date=d).defer("data"),
        "history": Correction.objects.filter(entry__date=d),
        "goals": Goal.objects.filter(done=False, activity__isnull=False)})

def year_view(request):
    sync()
    year, today = year_of(request), timezone.localdate()
    data = by_date(Entry.objects.filter(date__year=year))
    months = []
    for m in range(1, 13):
        weeks = []
        for w in calendar.monthcalendar(year, m):
            cells = []
            for n in w:
                if not n: cells.append(None); continue
                d = date(year, m, n)
                cls, pct = ("future", 0) if d > today else score(data.get(d, []))
                cells.append({"date": d, "cls": cls, "pct": pct})
            weeks.append(cells)
        months.append((date(year, m, 1), weeks))
    return render(request, "year.html", {"year": year, "months": months, "today": today})

def stats(request):
    sync()
    year, today = year_of(request), timezone.localdate()
    start, end = date(year, 1, 1), date(year, 12, 31)
    m = request.GET.get("month", "")
    if m.isdecimal() and 1 <= int(m) <= 12:
        start = date(year, int(m), 1); end = date(year, int(m), calendar.monthrange(year, int(m))[1])
    start, end = parse(request.GET.get("from"), start), parse(request.GET.get("to"), end)
    qs = Entry.objects.filter(date__range=(start, min(end, today)))
    activity = request.GET.get("activity", "")
    if activity.isdecimal(): qs = qs.filter(activity_id=activity)
    rows = list(qs.select_related("activity").order_by("date"))
    codes = by_date(qs)
    colours = {d: streak_colour(c, d == today) for d, c in codes.items()}
    def group(key):
        g = {}
        for e in rows: g.setdefault(key(e), []).append(e.status)
        return [(k, rate(v)) for k, v in g.items()]
    tracked = {d for d, c in codes.items() if any(s in ("C","M","N") for s in c)}
    tracked |= {x.date for x in Day.objects.filter(date__range=(start, end))
                if any(getattr(x, k) for k, _ in JOURNAL)}
    current, best = streaks(colours, min(end, today))
    cards = [("Days in " + str(year), 366 if calendar.isleap(year) else 365), ("Days tracked", len(tracked)),
        ("Complete days", sum("P" not in c for c in codes.values())),
        ("Completed", sum(e.status in DONE for e in rows)), ("Missed", sum(e.status in MISSED for e in rows)),
        ("Completion", f"{rate([e.status for e in rows])}%"), ("Current streak", current), ("Longest streak", best),
        ("Completed late", sum(e.status == "C" and e.original in ("M","A") for e in rows))]
    charts = [("By activity", group(lambda e: e.activity.name)),
        ("By month", group(lambda e: f"{e.date:%b %Y}")),
        ("By week", group(lambda e: f"Week of {e.date - timedelta(e.date.weekday()):%b %d}")),
        ("By day", group(lambda e: f"{e.date:%b %d}"))]
    return render(request, "stats.html", {"cards": cards, "charts": charts, "year": year, "start": start,
        "end": end, "activities": Activity.objects.all(), "activity": activity, "month": m,
        "months": [(str(i), calendar.month_name[i]) for i in range(1, 13)]})

KINDS = {"notes": (Note, ["title","body"]),
    "goals": (Goal, ["title","details","term","deadline","progress","done","activity"]),
    "activities": (Activity, ["name","active","start"])}

def listing(request, kind):
    if kind not in KINDS: raise Http404
    items = KINDS[kind][0].objects.all()
    if kind == "activities": items = items.filter(removed=False).order_by("id")
    return render(request, "list.html", {"kind": kind, "items": items})

def edit(request, kind, pk=None):
    if kind not in KINDS: raise Http404
    model, fields = KINDS[kind]
    sync()
    item = get_object_or_404(model, pk=pk) if pk else None
    was_active = item.active if kind == "activities" and item else True
    widgets = {f: forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d") for f in ("start","deadline")}
    form = forms.modelform_factory(model, fields=fields, widgets=widgets)(request.POST or None, instance=item)
    if form.is_valid():
        obj = form.save(commit=False)
        if not was_active and obj.active: obj.start = timezone.localdate()  # paused days are not "missed"
        if kind == "goals": obj.progress = 100 if obj.done else min(obj.progress, 100)
        obj.save()
        messages.success(request, "Saved.")
        return redirect("list", kind)
    return render(request, "form.html", {"kind": kind, "form": form, "item": item})

@require_POST
def delete(request, kind, pk):
    if kind not in KINDS: raise Http404
    item = get_object_or_404(KINDS[kind][0], pk=pk)
    if kind == "activities" and item.entry_set.exists():
        item.active, item.removed = False, True; item.save()  # keep the history
    else:
        item.delete()
    messages.success(request, "Removed.")
    return redirect("list", kind)

def history(request):
    sync()
    q, status, month = (request.GET.get(k, "").strip() for k in ("q","status","month"))
    entries = Entry.objects.select_related("activity").order_by("-date", "activity_id")
    days = Day.objects.order_by("-date"); fixes = Correction.objects.select_related("entry__activity")
    when = parse(request.GET.get("date"), None)
    if when: return redirect("day", when.isoformat())
    if len(month) == 7 and month.replace("-", "").isdecimal():
        y, m = month.split("-")
        entries = entries.filter(date__year=y, date__month=m); days = days.filter(date__year=y, date__month=m)
        fixes = fixes.filter(entry__date__year=y, entry__date__month=m)
    if status in ("C","M"): entries = entries.filter(status__in=DONE if status == "C" else MISSED)
    notes, goals = Note.objects.all(), Goal.objects.all()
    if q:
        cond = Q()
        for k, _ in JOURNAL: cond |= Q(**{f"{k}__icontains": q})
        days = days.filter(cond)
        entries = entries.filter(Q(details__icontains=q) | Q(activity__name__icontains=q))
        fixes = fixes.filter(Q(reason__icontains=q) | Q(entry__activity__name__icontains=q))
        notes = notes.filter(Q(title__icontains=q) | Q(body__icontains=q))
        goals = goals.filter(Q(title__icontains=q) | Q(details__icontains=q))
    photos = {}
    for p in Photo.objects.defer("data"):
        photos.setdefault(p.date, []).append(p)
    journal = {x.date: [(l, getattr(x, k)) for k, l in JOURNAL if getattr(x, k)] for x in days}
    journal = {d: v for d, v in journal.items() if v}
    wanted = set(journal) if q or not status else set()
    wanted |= {e.date for e in entries if q or status or e.status != "P"}
    if not q and not status:
        wanted |= {d for d in photos if not month or f"{d:%Y-%m}" == month}
    shown = sorted(wanted, reverse=True)[:60]
    acts = {}
    for e in Entry.objects.filter(date__in=shown).select_related("activity").order_by("activity_id"):
        acts.setdefault(e.date, []).append(e)
    records = [{"date": d, "score": score([e.status for e in acts.get(d, [])]), "entries": acts.get(d, []),
                "journal": journal.get(d, []), "photos": photos.get(d, [])} for d in shown]
    return render(request, "history.html", {"q": q, "status": status, "month": month,
        "records": records, "fixes": fixes[:100],
        "notes": notes[:50] if q else [], "goals": goals[:50] if q else []})

def image_type(data):
    if data.startswith(b"\xff\xd8\xff"): return "image/jpeg"
    if data.startswith(b"\x89PNG"): return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "image/webp"

@require_POST
def add_photo(request, day):
    d = parse(day, None)
    if not d or d > timezone.localdate(): raise Http404
    f = request.FILES.get("image")
    data = f.read() if f and f.size <= 10_000_000 else b""
    if image_type(data):
        tag = "physique" if request.POST.get("tag") == "physique" else "other"
        Photo.objects.create(date=d, data=data, tag=tag, caption=request.POST.get("caption", "")[:200])
        messages.success(request, "Photo added.")
    else:
        messages.error(request, "Choose a JPG, PNG or WEBP image under 10 MB.")
    return redirect("day", d.isoformat())

def photo(request, pk):
    data = bytes(get_object_or_404(Photo, pk=pk).data)
    return HttpResponse(data, content_type=image_type(data))

@require_POST
def delete_photo(request, pk):
    p = get_object_or_404(Photo, pk=pk); d = p.date; p.delete()
    return redirect("day", d.isoformat())

def photos(request):
    tag = request.GET.get("tag", "physique")
    items = list(Photo.objects.filter(tag=tag).defer("data").order_by("date", "id"))
    pair = [("First", items[0]), ("Latest", items[-1])] if len(items) > 1 else []
    return render(request, "photos.html", {"items": items[::-1], "pair": pair, "tag": tag})

def backups(request):
    if request.method == "POST":
        upload = request.FILES.get("file")
        if upload and not request.POST.get("confirm"):
            messages.error(request, "Tick the confirmation box to restore. Nothing changed.")
        elif upload:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "upload.sqlite3"; path.write_bytes(upload.read())
                try:
                    backup.restore(path)
                    messages.success(request, "Restored. Your previous data was backed up first.")
                except (ValueError, sqlite3.Error):
                    messages.error(request, "That is not a My Year backup. Nothing changed.")
        else:
            messages.success(request, f"Saved {backup.make_backup().name}")
        return redirect("backups")
    files = sorted(backup.settings.BACKUP_DIR.glob("*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    return render(request, "backups.html", {"files": [f.name for f in files]})

@require_POST
def download(request):
    path = backup.make_backup("download")
    return FileResponse(path.open("rb"), as_attachment=True, filename=path.name)

def export(request, what):
    sync()
    if what == "json":
        objs = [o for m in (Activity, Entry, Correction, Day, Note, Goal) for o in m.objects.all()]
        res = HttpResponse(serializers.serialize("json", objs, indent=1), content_type="application/json")
        name = "myyear.json"
    elif what in ("entries", "journal"):
        res = HttpResponse(content_type="text/csv; charset=utf-8"); res.write("\ufeff"); w = csv.writer(res)
        if what == "entries":
            w.writerow(["date","activity","status","original","details"])
            for e in Entry.objects.select_related("activity").order_by("date"):
                w.writerow([e.date, e.activity.name, e.get_status_display(), e.get_original_display(), e.details])
        else:
            w.writerow(["date"] + [l for _, l in JOURNAL])
            for x in Day.objects.order_by("date"): w.writerow([x.date] + [getattr(x, k) for k, _ in JOURNAL])
        name = f"{what}.csv"
    else:
        raise Http404
    res["Content-Disposition"] = f'attachment; filename="{name}"'
    return res
