# My Year

A personal life tracker that runs on your own computer. Record each day, see how consistent you are, and keep a picture of the whole year.

## Features
- Daily checklist: done, missed, not applicable or pending, with notes
- Automatic marking of past items that were never updated
- Correction history that keeps the original state
- Daily journal: plans, lessons, accomplishments, problems and more
- Day photos, with a physique timeline and first/latest comparison
- Yearly calendar coloured by completion percentage
- Dashboard with streaks and charts, filtered by date or activity
- Goals, plans, notes and searchable history
- Backup, restore, CSV and JSON export
- Light and dark mode

Built with Python, Django, SQLite, HTML, CSS and a little JavaScript.

## Requirements
Python 3.10 or newer. Internet is needed once, to install Django.

## Run on Windows
Double-click `run.bat`.

## Run on macOS or Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
Then open http://127.0.0.1:8000

## How tracking works
- A new day starts as pending. Once it ends, untouched items show as "Missed (not updated)".
- To correct a past day, type the reason first, then choose the new state.
- Tracking starts on the day of first setup. Change an activity's start date to go further back.

| Completed | Calendar colour |
|-----------|-----------------|
| 100%      | Deep green      |
| 70–99%    | Light green     |
| 40–69%    | Amber           |
| 1–39%     | Orange          |
| 0%        | Red             |

A day counts towards a streak at 60% or more (`GOOD_DAY` in `tracker/logic.py`).

## Your data
Everything, including photos, is stored in `myyear.sqlite3`. It is listed in `.gitignore`, so it is not pushed to GitHub, and **Git is not a backup of your records**.

- A backup is made on your first visit to Today each day, and the last 14 are kept in `backups/`.
- Use the Backups page to back up, download, restore or export, and keep a copy on another drive.
- The JSON export does not include photos.
- Command line: `python manage.py backup`

## Tests
```bash
python manage.py test tracker
```

## Note
This app is for local use only. It has no login and runs in debug mode, so do not host it on a public server. The time zone is set in `config/settings.py` (default: Asia/Kathmandu).