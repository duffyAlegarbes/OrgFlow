# OrgFlow

Student organization management for CIT-U: organization directory and membership, document repository,
projects and tasks, finance ledger, accreditation with the Student Success Office (SSO), KPI tracking
against institutional student agendas, a campus feed, and notifications.

Django 5.2 LTS · Python 3.12+ · PostgreSQL in production (SQLite for local development).

## Quick start (local)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -r requirements/dev.txt
copy .env.example .env            # then set SECRET_KEY and DEBUG=True
python manage.py migrate
python manage.py seed_orgflow     # demo data (DEBUG and a local database only); demo password: OrgFlowPass2026!
python manage.py runserver
```

Demo accounts: `<acr>_pres`, `<acr>_off`, `<acr>_mem` for `icpep, pice, iiee, jpsme, acip, psych, hasbo, jahtex, jpmap`,
`wildcat_applicant` (non-member) and `sso_admin` (Student Success Office).

## Roles

| Role | How it is granted | Can do |
|---|---|---|
| Member | Officer approves a join request | View their org's projects, documents, finance, KPIs, accreditation status |
| Officer / President | President assigns role | Manage projects, documents, ledger, KPIs, posts, accreditation package; President manages members |
| Adviser | President assigns role | Endorses the org's events, budget requests and accreditation package (optional); receives accreditation decisions |
| SSO staff | Add the user to the **Student Success Office** group (Django admin) | Review accreditation, approve organizations and change their standing (probation, inactive), manage cycles and agendas, read every org's finance and documents |
| Administration viewer | Add the user to the **University Administration** group | Read-only campus analytics and export, including finances |
| Student government officer | SSO verifies the org as student government | Pin posts, review petitions, read-only campus analytics without finances |
| IT admin | `is_superuser` | Django admin at `ADMIN_URL` (default `/it-admin/`) |

`is_staff` no longer grants SSO powers.

## Project layout

```
config/            settings (base.py, test.py), urls, wsgi/asgi
apps/core/         dashboard, health check, shared forms & upload validators
apps/accounts/     login, registration, profile, settings, password reset, login throttling
apps/organizations/  organizations, memberships, permissions.py (single source of access rules)
apps/documents/    repository + access-checked downloads
apps/projects/  apps/finance/  apps/kpi/  apps/posts/  apps/notifications/
apps/accreditation/  cycles, requirements, submissions, services.py (workflow state machine)
templates/  static/  tests/  docs/  scripts/
```

## Tests and checks

```bash
python manage.py test tests --settings=config.settings.test   # security matrix + seeded smoke test
ruff check .
python manage.py makemigrations --check --dry-run
```

CI (`.github/workflows/ci.yml`) runs all of the above plus `check --deploy`, `collectstatic` and `pip-audit`.

## Deploying

1. Set environment variables from `.env.example`. **Required:** `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`,
   `CSRF_TRUSTED_ORIGINS`, `SITE_URL`, email settings. `DEBUG` defaults to `False`, and HTTPS hardening
   (HSTS, secure cookies, redirect) is on unless `USE_HTTPS=False`. Behind a TLS-terminating proxy set `BEHIND_PROXY=True`.
2. `pip install -r requirements.txt` (installs `requirements/prod.txt`).
3. `python manage.py migrate` and `python manage.py collectstatic --noinput` (served by WhiteNoise).
4. Run `gunicorn config.wsgi` (see `Procfile` / `Dockerfile`). Health check: `GET /healthz/`.
5. Uploaded files live in `MEDIA_ROOT`; put it on persistent storage and back it up with the database.
   Only logos and avatars are publicly served; documents are streamed through an access-checked view.

On Supabase, `migrate` also turns on row level security for every table, because Supabase's public REST API can
otherwise read them. Django is not affected: it connects as the table owner. `manage.py` uses whatever `DATABASE_URL`
is in `.env`, so point it at a local SQLite file while developing.

Schedule these once a day (cron or Task Scheduler): `python manage.py send_accreditation_reminders` and
`python manage.py send_task_reminders`. Running one twice in a day sends its reminders twice.

### Upgrading an existing database from OrgFlow 1.x

The `login`, `register`, `profile`, `user_settings` and `home` apps were merged into `accounts` and `core`
(table names are unchanged). Run once:

```bash
python manage.py migrate --fake-initial
python manage.py remove_stale_contenttypes --noinput
```

## Docs

- `docs/IMPROVEMENT_PLAN.md`: the roadmap from the multi-role review
- `docs/reviews/`: the five reviews (University Admin, Technical Supervisor, SSO, SSG, student)
