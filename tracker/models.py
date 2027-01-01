from django.db import models
from django.utils import timezone

STATUS = [("P","Pending"),("C","Completed"),("M","Missed"),("A","Missed (not updated)"),("N","Not applicable")]
JOURNAL = [("journal","Journal"),("tomorrow","Plans for tomorrow"),("lessons","Lessons learned"),
    ("accomplished","Accomplishments"),("problems","Problems"),("pleasure","Pleasure and entertainment"),
    ("events","Important events"),("observations","Observations")]

class Activity(models.Model):
    name = models.CharField(max_length=80)
    active = models.BooleanField(default=True)
    removed = models.BooleanField(default=False)
    start = models.DateField(default=timezone.localdate, help_text="Tracked from this date")
    def __str__(self): return self.name

class Entry(models.Model):
    activity = models.ForeignKey(Activity, models.PROTECT)
    date = models.DateField()
    status = models.CharField(max_length=1, choices=STATUS, default="P")
    original = models.CharField(max_length=1, choices=STATUS, blank=True)  # as it stood when the day ended
    details = models.TextField(blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["activity","date"], name="one_per_day")]

class Correction(models.Model):
    entry = models.ForeignKey(Entry, models.CASCADE, related_name="corrections")
    old = models.CharField(max_length=1, choices=STATUS)
    new = models.CharField(max_length=1, choices=STATUS)
    reason = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-at","-id"]

class Day(models.Model):
    date = models.DateField(unique=True)
for key, label in JOURNAL:
    Day.add_to_class(key, models.TextField(label, blank=True))

class Note(models.Model):
    title = models.CharField(max_length=150)
    body = models.TextField(blank=True)
    updated = models.DateTimeField(auto_now=True)
    class Meta: ordering = ["-updated"]

class Goal(models.Model):
    title = models.CharField(max_length=150)
    details = models.TextField("Plan / details", blank=True)
    term = models.CharField(max_length=5, choices=[("short","Short-term plan"),("long","Long-term goal")], default="short")
    deadline = models.DateField(null=True, blank=True)
    progress = models.PositiveIntegerField("Progress %", default=0)
    done = models.BooleanField("Completed", default=False)
    activity = models.ForeignKey(Activity, models.SET_NULL, null=True, blank=True, verbose_name="Linked activity")
    class Meta: ordering = ["done","deadline"]

class Photo(models.Model):  # stored in the database so backups include it
    date = models.DateField(db_index=True)
    data = models.BinaryField()
    tag = models.CharField(max_length=10, default="physique")
    caption = models.CharField(max_length=200, blank=True)
    class Meta: ordering = ["date", "id"]
