from django.urls import path
from . import views as v
urlpatterns = [
    path("", v.day, name="today"), path("day/<str:day>/", v.day, name="day"),
    path("year/", v.year_view, name="year"), path("stats/", v.stats, name="stats"),
    path("history/", v.history, name="history"), path("backups/", v.backups, name="backups"),
    path("backups/download/", v.download, name="download"), path("export/<str:what>/", v.export, name="export"),
    path("photos/", v.photos, name="photos"), path("photos/add/<str:day>/", v.add_photo, name="add_photo"),
    path("photos/<int:pk>/", v.photo, name="photo"), path("photos/<int:pk>/delete/", v.delete_photo, name="delete_photo"),
    path("<str:kind>/", v.listing, name="list"), path("<str:kind>/new/", v.edit, name="new"),
    path("<str:kind>/<int:pk>/", v.edit, name="edit"), path("<str:kind>/<int:pk>/delete/", v.delete, name="delete"),
]
