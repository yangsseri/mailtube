# Django web integration (administrator only)

This directory is a reusable Django app. It deliberately does not include OpenSearch.
All views use `staff_member_required`, so only authenticated users with `is_staff=True` can search, view, or download mail.

## Add to an existing Django project

1. Copy `mailarchive` into the Django project.
2. Add `mailarchive` to `INSTALLED_APPS`.
3. Include `path('mail-archive/', include('mailarchive.urls'))` in the project URL configuration.
4. Configure Django DATABASES to use the same PostgreSQL database.
5. Create a small number of staff users with `python manage.py createsuperuser` or set `is_staff=True`.
6. Do not run migrations for archive tables; models use `managed=False`.

HTML mail is not rendered in V5. The plain-text body is displayed to avoid active content, tracking pixels, scripts, and unsafe remote resources.

Django and its offline wheels are not bundled in the collector wheel directory. Add an approved Django wheel and dependencies to a separate web-server offline repository.
