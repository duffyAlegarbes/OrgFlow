# OrgFlow — Technical Supervisor Audit (pre-production sign-off, CIT-U)

Auditor role: Senior SE / IT Systems Supervisor · Date: 2026-12-16
Scope: `c:\DUFFY\OrgFlow\OrgFlow` (Django 4.2.30, 13 apps), running instance at http://127.0.0.1:8765 (seeded SQLite), desktop + mobile (Playwright/Edge).
Method: full read of every view/model/url/settings file, template grep, `check --deploy`, `makemigrations --check`, 35+ live HTTP probes (`scratchpad/tech_verify.py`, results in `reports/tech_verify_results.json`), query-count profiling with `CaptureQueriesContext` on a **copy** of the DB, destructive probes (slug DoS, state transitions) only on a throw-away DB copy. Code was not modified. All TECHQA test rows I created on the shared DB were removed afterwards.

**Verdict: NOT APPROVED for production.** The feature set is reasonable and the per-view permission checks are mostly present, but there are several verified Critical/High issues: a publicly known SECRET_KEY, uploaded "private" documents served to anyone without login, state-changing GET endpoints (CSRF), a one-request persistent DoS of the org directory, no production static/media story, an unreachable production database, an end-of-life Django version, and zero automated tests.

---

## 1. Executive summary

| Area | Rating | Headline |
|---|---|---|
| Security | **Fail** | 3 Critical, 7 High, ~10 Medium (most verified live) |
| Deployment readiness | **Fail** | Prod DB unreachable; no STATIC_ROOT (collectstatic crashes); media unserved when DEBUG=False; Django 4.2 is EOL (since Apr 2026); no WSGI server in requirements |
| Correctness / robustness | Poor | No forms; unvalidated POST data → verified HTTP 500s on bad numbers/dates; invalid choice values stored |
| Performance | Acceptable at seed scale, won't scale | 2 verified N+1s; no pagination anywhere; 2 extra queries on every request; 460 lines of inline CSS on every page |
| Structure / maintainability | Below par | 13 micro-apps, permission logic copy-pasted ~25 times, no forms/services, stray files, migration drift |
| Testing / CI | **Absent** | 0 tests (5 empty `tests.py`), no CI, no linter, no README |
| UI (desktop/mobile) | Good | 15 pages × 2 viewports: no horizontal overflow, no console errors; tables hide right-hand columns on mobile |

Top five things to fix before go-live:
1. Rotate SECRET_KEY and remove the hard-coded fallback.
2. Serve documents through an authenticated download view, not `/media/`.
3. Require POST for every state change.
4. Use Django forms or model validation everywhere.
5. Provide a real production config: settings split, whitenoise/STATIC_ROOT, private media storage, a working DB, Django 5.2 LTS, and tests plus CI.

---

## 2. Security findings

Legend: **V** = verified against the running app (or a DB copy), **C** = confirmed by code reading.

### CRITICAL

**S1. SECRET_KEY is effectively public.** *V*
- Evidence: `orgflow_config/settings.py:21-24` hard-codes the fallback `'django-insecure-yy-%*mn8…'`, and that file is committed to git. I checked the `.env` value without printing it: it is **byte-identical to the committed fallback** (len 66, `django-insecure-` prefix). `check --deploy` reports `security.W009`.
- Impact: anyone with repo access can forge session cookies (for example, log in as `sso_admin` or a superuser), password-reset tokens and signed data.
- Fix: generate a new 50+ character random key and keep it only in the deployment secret store. Make it mandatory: `SECRET_KEY = os.environ["SECRET_KEY"]`, with no fallback. Rotate it now; every existing session becomes invalid.

**S2. "Private" org documents are downloadable by anyone, unauthenticated, via predictable URLs.** *V*
- Evidence: `orgflow_config/urls.py:23-24` serves `MEDIA_ROOT` statically. `Document.is_public` (`documents/models.py:20`) is enforced only in the list view's queryset (`documents/views.py:26-27`), never on the file itself. Live result: `GET /media/org_documents/icpep_financial_plan.txt` with no cookie returns **200** (the doc has `is_public=False`). File names keep the uploader's original name (`acip_financial_plan.txt`, `<acr>_cbl_2026.txt`), so they are guessable.
- The leak is amplified by S6: the accreditation page shows non-members the `/media/...` link of every attached document, private ones included (verified: psych_mem saw `/media/org_documents/icpep_financial_plan.txt`).
- In production (`DEBUG=False`) the same `if settings.DEBUG` means **no documents are served at all**: downloads break, or ops will "fix" it by exposing `/media/` publicly in nginx, which recreates the leak.
- Fix: store documents outside the web root (or in a private bucket). Add `documents:download/<id>` that checks org membership / `is_public`, then streams with `FileResponse` or `X-Accel-Redirect` / signed URLs. Rename uploads to UUIDs. Keep only logos and avatars public.

**S3. Production database is unreachable; settings fallback is broken.** *V*
- Evidence: `.env` `DATABASE_URL` points to `aws-0-ap-southeast-1.pooler.supabase.com:5432`. `manage.py showmigrations` fails with `FATAL: (ENOTFOUND) tenant/user postgres.<project-ref> not found` on all 3 pooler IPs. The Supabase project was deleted, paused or renamed. The "safety" fallback in `settings.py:96-102` (`sqlite:///db.sqlite3` with `ssl_require=True`) **also fails**: `TypeError: Connection() got an unexpected keyword argument 'sslmode'`. So the app cannot start with its own settings anywhere.
- Fix: provision a CIT-U-owned Postgres and set `ssl_require` only for postgres URLs. Document the DB setup in a README and add a health check.

### HIGH

**S4. State-changing actions accept plain GET (CSRF / drive-by link).** *V*
Django's CSRF middleware only protects unsafe methods. Under the default `SameSite=Lax`, a top-level navigation from another site, or a link pasted into a chat or email, still carries the session cookie.

| Endpoint | Code | Verified effect of a bare GET |
|---|---|---|
| `/documents/delete/<id>/` | `documents/views.py:97-120`; GET link `templates/documents/list.html:140` | document deleted |
| `/posts/delete/<id>/` | `posts/views.py:149-165`; link `posts/feed.html:131` | post deleted |
| `/projects/activity/<id>/toggle/` | `projects/views.py:198-221`; link `projects/detail.html:106` | status toggled |
| `/organizations/<slug>/join/` and `/leave/` | `organizations/views.py:118-161` (template uses POST, view does not enforce it) | membership created, then deleted |
| `/accreditation/org/<slug>/submit/` | `accreditation/views.py:111-141` | **an Approved submission was reverted to "Submitted"** (tested on DB copy) |
| `/notifications/read/<id>/`, `/read-all/` | `notifications/views.py:17-30` | marked read |
| `/login/logout/` | `login/urls.py:9` (Django 4.2 `LogoutView` still allows GET, deprecated) | logged out |

Fix: put `@require_POST` on all of these and convert the GET links into small `<form method="post">` with `{% csrf_token %}`. Only `transaction_delete_view` currently checks `request.method == "POST"`, and even it falls through to a redirect on GET.

**S5. One request by any student permanently breaks the Organizations Directory for everyone (persistent DoS).** *V (DB copy)*
- Evidence: `org_create_view` (`organizations/views.py:66-111`) lets any logged-in user create an org. `Organization.save()` (`organizations/models.py:38-41`) sets `slug = slugify(name)`, with no fallback for an empty result. Creating an org named `!!!` returns 500 for the creator; the row with `slug=''` is still saved (Active). After that, `/organizations/` returns **500 for every user** (`NoReverseMatch … slug ''`).
- Related: names that differ only in punctuation (`Chess Club` vs `Chess-Club`) pass the `name__iexact` check, then crash with an `IntegrityError` (500).
- Fix: validate the slug in a form, make it unique (suffix `-2`), reject an empty slug, and wrap the org and membership creation in `transaction.atomic`.

**S6. Cross-org information disclosure (IDOR-style missing membership checks on read views).** *V*
As `psych_mem` (not an ICpEP member):
- `/accreditation/org/<icpep>/` → 200. It shows accreditation status and SSO remarks, plus `/media` links to attached documents, private financial plan included (`accreditation/views.py:14-66`, no membership check). `available_documents = Document.objects.filter(organization=org)` (line 56) ignores `is_public`.
- `/projects/org/<icpep>/` and `/projects/detail/<id>/` → 200, including budget allocated / spent / remaining and the full member roster (`projects/views.py:11-76`).
- `/kpi/org/<icpep>/` → 200 (`kpi/views.py:7-51`).
- Correctly blocked: finance ledger (302) and private documents in the document list.
- Fix: decide explicitly what is public (a profile page, for example) and enforce membership for accreditation, project detail and budget figures through a shared permission helper (see §5).

**S7. GET by a non-member writes an accreditation record under the non-member's name.** *V*
`org_accreditation_view` performs `AccreditationSubmission.objects.get_or_create(..., defaults={'submitted_by': request.user})` on **GET** for any authenticated user (`accreditation/views.py:34-38`). Verified: psych_mem visiting a newly created org's page created a Draft submission with `submitted_by=psych_mem`, and SSO notifications later go to that user (`accreditation/views.py:196-201`). Fix: create the submission only on officer POST, and never in a read view.

**S8. Accreditation state machine not enforced server-side.** *V (DB copy)*
- `submit_accreditation_view` doesn't check the current status, so an officer can move **Approved → Submitted** (verified). The template hides the button via a substring hack (`submission.status in 'Draft Requires Revision'`, `templates/accreditation/org_status.html:74,140`), but the view doesn't care.
- `attach_document_view` blocks only `Submitted` and `Approved` (`:92`); attaching during "Under Review" is allowed.
- `sso_review_view` lets SSO approve a **Draft** with no documents (verified); `approve` also force-sets `organization.status='Active'` (`:180-183`).
- Fix: an explicit transition table (`ALLOWED = {'Draft': {'Submitted'}, ...}`) checked in a service function.

**S9. Upload validation is extension-only; there is no content check.** *V*
- `orgflow_config/validators.py:13-41` checks only `os.path.splitext(name)` and size. Verified: an HTML/JS payload named `.png` was accepted and then served anonymously from `/media/`. A non-image named `.jpg` was accepted as a profile photo (Pillow never opens it, because views call `objects.create`/assignment directly, which bypasses `ImageField` form validation).
- `nosniff` and the `image/png` content type mitigate direct XSS today, but there's no defence in depth. `.doc/.xls/.ppt` (macro-capable legacy Office formats) are allowed.
- Size is checked only after Django has streamed the whole file to disk, and no web-server body limit is configured.
- Fix: verify images with `Pillow.Image.verify()` (`forms.ImageField`), verify magic bytes for documents (python-magic / `filetype`), drop legacy Office formats or AV-scan them, set `Content-Disposition: attachment` in the download view, and cap the request body at the proxy.

**S10. No brute-force protection on login.** *V*
25 consecutive wrong passwords for `wildcat_applicant` all returned 200 with no delay, and the next correct password logged in. There's no throttling, lockout or CAPTCHA (`login/views.py`). Fix: `django-axes` or `django-ratelimit`, plus an audit log of failed logins.

### MEDIUM

**S11. Business-logic authorization gaps.**
- *V* Any student can create an organization that is **instantly `Active`**, becomes its President, and bypasses SSO accreditation (`organizations/views.py:91-108`). `category` isn't validated (stored `NotACategory`). It's unlimited and unmoderated.
- *V* An officer can assign a project task to **any user id in the system**, including non-members, and that user gets a notification (`projects/views.py:168-174,183-190`). This works as a notification-spam vector; the assignee should come from the org's active members.
- *C* A President can demote themselves or the only other President, which leaves the org with no President (`organizations/views.py:186-191`). Roles can be set on Pending/Rejected memberships. `approve_request` doesn't check that the target is Pending.
- *C* A post author can still edit or delete their post after losing officer status (`posts/views.py:115-165`).
- *C* Deleting a repository document silently cascades into `SubmittedDocument`, even for Approved submissions (`accreditation/models.py:46`, `on_delete=CASCADE`). The document file is never removed from storage, which leaves orphans.

**S12. Mass-assignment / unvalidated enum fields (no forms).** *V*
Choice fields are written straight from `request.POST`: `post_type` (stored `TECHQA_BOGUS_TYPE`, `posts/views.py:70`), `transaction_type` (stored `Refund`, which is **silently excluded from both Income and Expense totals**, `finance/views.py:74`), `category` (documents, finance, orgs), `project.status`, `partnership_status`, `target_category`. `objects.create()` doesn't run `full_clean()`. Fix: ModelForms or `full_clean()`.

**S13. Unhandled input → HTTP 500 (and stack traces while DEBUG=True).** *V*
- 500 responses: non-numeric KPI `target_value` (`kpi/views.py:72-86`), non-numeric `budget_allocated` (`projects/views.py:98,144`), invalid `transaction_date` (`finance/views.py:77`), `amount=1e20` (exceeds `max_digits=12`), `amount=NaN` (`Decimal('NaN') <= 0` raises).
- *C* `achieved_value` in `kpi_target_update_view:113-116` and dates in `sso_cycles_view:223` have the same issue.
- *C* Negative KPI or budget values are accepted.

**S14. DEBUG defaults to True; error pages leak internals.** *V*
`settings.py:27` defaults `DEBUG` to True, and `.env` sets `DEBUG=True`. With DEBUG on, `/nonexistent-page/` returns Django's technical 404 page, which lists every URL pattern; any 500 shows a full traceback with settings. Fix: default to False and require explicit opt-in for dev.

**S15. Transport and session hardening incomplete.** *V (`check --deploy`)*
- `check --deploy` reports W004 (no HSTS), W008 (no SSL redirect), W009 (secret key), W012/W016 (session/CSRF cookies not Secure). `USE_HTTPS` defaults to False even when DEBUG is False (`settings.py:172-175`).
- No CSP. `SECURE_BROWSER_XSS_FILTER` (`:167`) has no effect in Django 4.x.
- Sessions use the 2-week default with no idle timeout, which is too long for a system holding finances.
- `CSRF_TRUSTED_ORIGINS` is unset, so login will fail behind an HTTPS proxy on a custom domain.
- Headers seen live: `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`, `COOP` (good, Django defaults).

**S16. Role model coupled to `is_staff`.** *V*
SSO authority equals `user.is_staff` (`accreditation/views.py:147,169,213`; `kpi/views.py:124`). `sso_admin` can also log into `/admin/` (200). Django admin is mounted at the default `/admin/` path. Fix: a dedicated `SSO` group or permission (`@permission_required('accreditation.review_submission')`). Keep `is_staff` for IT only, move admin to a non-default path, and restrict it by IP or VPN.

**S17. Outdated / unsupported dependencies.** *C*
- `Django==4.2.30`: the 4.2 LTS line reached **end of extended support in April 2026**, so there are no more security patches. Upgrade to 5.2 LTS.
- No `pip-audit` or Dependabot.
- Bootstrap 5.3.0 and Bootstrap Icons are loaded from jsDelivr **without SRI** (`templates/base.html:9,13,619`; `500.html:7`), plus Google Fonts (a privacy consideration under the PH Data Privacy Act, and a third-party availability dependency).

**S18. Data-integrity hazards via `on_delete=CASCADE` on user FKs.** *C*
Deleting (rather than deactivating) a user deletes org assets:
- `Document.uploaded_by` → org documents vanish (`documents/models.py:16`)
- `Post.author` (`posts/models.py:14`)
- `AccreditationSubmission.submitted_by` → **an org's accreditation record disappears** (`accreditation/models.py:35`)

Use `SET_NULL`/`PROTECT` and deactivate users instead.

### LOW

- **S19** Password policy is Django's default (min 8, common/numeric/similarity). That's acceptable; consider min 10–12 for officers and SSO. Register reveals whether a username exists (standard, acceptable). There's no email verification, and no `@cit.edu` domain restriction, so anyone can register.
- **S20** `print("Login errors:", form.errors)` and `print("Form errors:", ...)` (`login/views.py:17`, `register/views.py:17`) write usernames and validation errors to stdout. There's no structured logging (no `LOGGING` setting) and no audit trail for finance or role changes.
- **S21** The profile e-mail is saved unvalidated and non-unique (`profile/views.py:27-38`; verified on copy: `not-an-email` stored).
- **S22** Login ignores `?next=` (always redirects to `/`; verified). It's not an open redirect, but it's a usability bug. Use `LoginView` and `url_has_allowed_host_and_scheme`.
- **S23** The seed command `seed_orgflow` creates accounts with a shared, printed password (`seed_orgflow.py:313,333,549`) and has no `DEBUG`/environment guard. It must never run against production.
- **S24** Committed media includes a personal academic PDF and a personal profile photo (`media/org_documents/Apriori_Algorithm_ALEGARBES_MACADANGDANG.pdf`, `media/profile/IMG_6391_copy.jpg`), and untracked uploads sit in the working tree. Remove `media/` from git (and from history if it holds PII) and add it to `.gitignore`.
- XSS: **not found**. Post title/content with `<script>`/`onerror` payloads render escaped (verified). The only `|safe` uses are Django's own `help_text` (`register.html:86`, `settings.html:169`), so the risk is low.

---

## 3. Performance / efficiency

Measured with `CaptureQueriesContext` on a DB copy (icpep_pres / sso_admin):

| Page | Queries (seed) | Queries after +40 docs/posts/notifs/members, +20 agendas, +60 orgs | HTML size |
|---|---|---|---|
| `/` home | 15 | — | 39 KB |
| documents list | 13 | **93** (2 per document) | 36 → 139 KB |
| KPI dashboard | 14 | **54** (2 per agenda) | 39 → 153 KB |
| posts feed | 9 | 9 | 56 → **184 KB** |
| org directory | 8 | 8 | 50 → 150 KB |
| notifications | 7 | 7 | 25 → 82 KB |
| manage members | 11 | 11 | 34 → 140 KB |

**P1. N+1 in document list** (*V*). The template dereferences `doc.uploaded_by` and its `profile` per row; the view lacks `.select_related('uploaded_by', 'uploaded_by__profile')` (`documents/views.py:23`).

**P2. N+1 in KPI dashboard** (*V*). `kpi/views.py:26-42` loops agendas, then runs `KPITarget.objects.filter(...)`, `.count()`, then iterates in Python (2–3 queries per agenda; `agendas.count()` is also evaluated twice). Replace with one `KPITarget.objects.filter(organization=org).select_related('agenda')` grouped in Python, or `prefetch_related(Prefetch('kpi_targets', queryset=...))`. Compute progress with a DB aggregate.

**P3. No pagination anywhere.** Feed, directory, notifications, ledger, documents, members and SSO dashboard all render the whole table, so page weight grows linearly (feed 184 KB at 49 posts). Add `Paginator` (20–25 per page) and keyset pagination for the feed.

**P4. Duplicate and split aggregates.**
- Income and expense are computed as 2 separate `SUM` queries in `home/views.py:45-46`, `finance/views.py:27-28`, `projects/views.py:60`. Use one `aggregate(income=Sum('amount', filter=Q(transaction_type='Income')), expense=Sum(..., filter=Q(...'Expense')))`.
- The home view runs 3 membership `COUNT`s (`exists()` + `.count()` + `count()` on the same queryset, lines 13, 58); the org detail view runs 3 counts.

**P5. Per-request overhead.**
- Two context processors run a query on **every** request, including anonymous and error pages (`notifications/context_processors.py:6`, `user_settings/context_processors.py:6`). Cache per request, store `dark_mode` in the session, or use `select_related` from the user.
- `profile/signals.py:17-21` re-saves the Profile on every `User.save()`, including the `last_login` update on every login: one wasted UPDATE per login.

**P6. Missing composite indexes** for hot filters: `Notification(recipient, is_read)`, `OrganizationMembership(organization, status)`, `FinancialTransaction(organization, transaction_type)`, `Post(-created_at)`, `Document(organization, -uploaded_at)`. FK single-column indexes exist; unique constraints `(organization, cycle)` on `AccreditationSubmission` and `(submission, requirement)` on `SubmittedDocument` are **missing**. That's a correctness issue too: duplicate submissions are possible under concurrent `get_or_create`.

**P7. Front-end assets.**
- `base.html` embeds **460 lines of inline CSS** (lines 15-475), resent on every page view and never cached. 20 templates have their own `<style>` blocks in addition to per-app CSS files.
- 13 per-app CSS and 13 per-app JS files: `finance.js` is **0 bytes** but still requested; the `home.js` `alertAction()` is a "coming soon" placeholder; several JS files are ~110-byte stubs.
- No bundling, minification, `ManifestStaticFilesStorage` or cache-busting.
- Bootstrap CSS+JS, Icons and 2 Google font families load from 3 third-party origins on every page.
- Fix: move the inline CSS to `static/css/base.css`, delete empty files, serve with WhiteNoise + `CompressedManifestStaticFilesStorage` (long cache headers), and self-host Bootstrap and fonts (or add SRI).

**P8. Settings.** `conn_max_age=600` with the Supabase **pooler on port 5432** (session mode). With PgBouncer, use the transaction pooler (6543) with `conn_max_age=0` / `DISABLE_SERVER_SIDE_CURSORS`, or keep session mode with a bounded worker count. There's no caching backend configured at all.

---

## 4. Structure & code quality

Current state:
- **13 Django apps for ~2,000 LOC of app code.** `login` (20 LOC), `register` (20), `profile` (42), `user_settings` (35) and `home` are trivial apps with empty `models.py` / `admin.py` / `tests.py`. `notifications` is a 29-LOC app.
- **No `forms.py` anywhere.** Every view parses `request.POST.get(...)` by hand, which is the root cause of S12/S13/S21.
- **No service layer.** Business rules (accreditation transitions, membership approval with notification, balance computation) live inline in views and are duplicated.
- **Permission logic copy-pasted ~25 times**: `OrganizationMembership.objects.filter(user=..., organization=org, status='Active'[, role__in=['President','Officer']]).first()`, then `is_officer = membership and membership.role in [...]`. Role strings are literals everywhere (no `TextChoices`).
- `login_url='login:login'` is repeated on every decorator even though `LOGIN_URL` is set.
- **Migration drift** (*V*): `makemigrations --check` wants `kpi/0002_alter_kpitarget_metric_name_and_more.py`, so the models and migrations differ.
- **Stray / misleading files:**
  - `c:\DUFFY\OrgFlow\models.py`: a stale (Sep 28) monolithic copy of models outside the repo, with different `related_name`s (`profile`, `settings`).
  - `generate_presentation.py` (847 LOC) and `OrgFlow_Presentation.pptx` (84 KB) are untracked in the repo root.
  - The parent folder `c:\DUFFY\OrgFlow` is a *separate, empty git repo* wrapping the real repo.
  - `media/` is committed.
  - `settings.py` header says "Generated by Django 6.1.1", but the project runs Django 4.2.
  - Doc links point to Django 6.1 docs.
  - Comments mention "Supabase" in a model signal and "PDF Step 4".
  - `MAILERS = {...}` (`settings.py:154-158`) is **not a Django setting** and does nothing; `EMAIL_BACKEND` is unset, so password-reset or notification e-mail would try SMTP on localhost.
- `requirements.txt` is **UTF-16 LE with CRLF**, which many tools (Dependabot, some CI images, `pip-compile`) mishandle. It pins both `psycopg` and `psycopg-binary` and has no prod server (gunicorn/uvicorn), no whitenoise, and no separation of dev and prod dependencies.
- `Organization.status` "Pending/Inactive" orgs are still reachable by slug. `OrganizationMembership.Meta.ordering = ['-role', ...]` relies on reverse-alphabetical role names ("President" > "Officer" > "Member" > "Adviser") rather than a rank.
- Templates: there's no partials/includes for repeated cards or tables. The status-check substring hack is at `org_status.html:74,140`.

### Proposed target structure

```
orgflow/
├── README.md                 # setup, env vars, run, test, deploy
├── pyproject.toml            # ruff, black, pytest, coverage config
├── requirements/
│   ├── base.txt  (UTF-8, Django 5.2 LTS, psycopg[binary], whitenoise, django-axes, python-magic, django-environ)
│   ├── dev.txt   (pytest-django, factory-boy, coverage, ruff, pre-commit, django-debug-toolbar)
│   └── prod.txt  (gunicorn, sentry-sdk, django-storages)
├── .env.example              # keys only, no values
├── .pre-commit-config.yaml
├── .github/workflows/ci.yml  # ruff, makemigrations --check, check --deploy, pytest+coverage, pip-audit
├── Dockerfile / Procfile
├── manage.py
├── config/
│   ├── settings/{base.py, dev.py, prod.py, test.py}
│   ├── urls.py  wsgi.py  asgi.py
├── apps/
│   ├── accounts/       # login, register, profile, user_settings, context processors (merged)
│   │   ├── models.py (Profile, UserSettings) forms.py views.py urls.py signals.py tests/
│   ├── organizations/  # Organization, Membership, roles (TextChoices), permissions.py, services.py
│   │   ├── permissions.py   # get_membership(), require_member/require_officer decorators, OrgPermissionMixin
│   │   ├── services.py      # approve_membership(), change_role() with invariants
│   ├── documents/      # Document + protected download view, storage backend, validators
│   ├── projects/       # Project, Activity
│   ├── finance/        # Transaction, ledger service (single aggregate)
│   ├── accreditation/  # Cycle, Requirement, Submission + state machine in services.py
│   ├── kpi/            # Agenda, KPITarget
│   ├── posts/          # Post, Partnership (feed)
│   ├── notifications/  # Notification + notify() service
│   └── core/           # home dashboard, base mixins, pagination helpers, error views, healthcheck
├── templates/  (base.html slim; partials/_card.html, _pagination.html, _member_row.html …)
├── static/     (css/base.css, one bundled app.css/app.js; no empty files)
├── scripts/    (generate_presentation.py — or move out of repo)
└── docs/       (architecture, data model, presentation assets)
```

---

## 5. Redundancies to consolidate

1. **Membership/role checks** (~25 copies across `organizations`, `documents`, `finance`, `projects`, `accreditation`, `kpi`, `posts`, `home`). Replace with `get_membership(user, org)`, `@org_member_required(officer=True)` / a CBV mixin, and an `OrganizationMembership.is_officer` property. Use `Role` / `MembershipStatus` `TextChoices`.
2. **Org lookup boilerplate** `get_object_or_404(Organization, slug=org_slug)` plus the membership fetch is repeated in every org-scoped view. Use one decorator that injects `org` and `membership`.
3. **Balance computation** is duplicated in `home/views.py:45-47` and `finance/views.py:27-29` (and the project variant). Move it to `FinancialTransaction.objects.balance_for(org)`.
4. **SSO staff gate**: the same 3-line `is_staff` check appears 4 times. Use `@user_passes_test` / `permission_required`.
5. **Manual POST parsing** in every create/edit view becomes `ModelForm`s (also kills S12/S13).
6. **Accounts apps**: `login` + `register` + `profile` + `user_settings` become one `accounts` app, and `home` becomes `core`. That cuts the app count from 13 to 10 and drops ~20 empty boilerplate files (`admin.py`, `models.py`, `tests.py`, `migrations/__init__.py`).
7. **Static assets**: 13 CSS + 13 JS stubs plus 20 inline `<style>` blocks plus 460 lines of inline CSS in base become one base stylesheet plus a few page modules. Delete `finance.js` (empty) and the `home.js` placeholder.
8. **Two models.py copies** (`c:\DUFFY\OrgFlow\models.py` vs the apps): delete the stale one.
9. **Notification creation** is inlined in 4 places. Use a `notify(user, type, msg)` service, which can also honour `email_notifications` (currently that preference is stored but never used; only `task_reminders` is checked, at `projects/views.py:184`).

---

## 6. Testing / CI / deployment gaps

- **Tests:** 0 test functions. `apps/{home,login,profile,register,user_settings}/tests.py` are empty stubs; the other 8 apps have no tests at all. Every security issue above would have been caught by simple permission tests. Minimum bar: pytest-django and factory-boy, a permission matrix test (anonymous / non-member / member / officer / president / SSO × every URL × GET/POST), form validation tests, and accreditation state-machine tests. Target ≥ 70% coverage on views and services.
- **CI:** none. No GitHub Actions, pre-commit, ruff/flake8/black, `pip-audit`, or `makemigrations --check` (which currently fails).
- **README / docs:** none. No `.env.example`, no setup or deploy instructions.
- **Settings split:** a single `settings.py` with `if not DEBUG` branches. Needs base/dev/prod/test.
- **Static in prod:** `STATIC_ROOT` is unset, so `collectstatic` **crashes** (`ImproperlyConfigured`, verified). There's no WhiteNoise, so with DEBUG=False the site would render unstyled.
- **Media in prod:** not served at all when DEBUG=False (`urls.py:23`). It needs a private storage plus download-view design (S2).
- **WSGI server:** none in requirements; there's no Dockerfile or Procfile. `runserver` must not be used in production.
- **Database:** the Supabase target is gone (S3), the SQLite fallback is broken, and there's no backup or restore plan for financial data.
- **Logging / monitoring:** no `LOGGING`, no error reporting (Sentry), no health endpoint, no audit log for finance and role changes.
- **Email:** `EMAIL_BACKEND` is not configured (`MAILERS` is ignored), and there's no password-reset flow in the UI.
- **Admin:** default `/admin/` path, and `is_staff` is shared with the SSO role.
- **`check --deploy` (DEBUG=False):** 5 warnings (W004, W008, W009, W012, W016); with DEBUG=True also W018.
- **Browser testing (Edge, 1440×900 and iPhone 13):** 15 pages × 2 viewports gave HTTP 200 with **no horizontal page overflow and no JS console errors**. On mobile, the ledger and manage-members tables scroll inside their cards, so the Amount and Assign-Role/Remove columns start off-screen without a visual scroll hint. Consider card-style rows below 576px. The 404 shown is Django's DEBUG technical page (2940 px wide on mobile); the custom `404.html`/`500.html` only appear when DEBUG=False.

---

## 7. Prioritized remediation list

**P0 — before any deployment (blockers)**
1. Rotate SECRET_KEY, remove the hard-coded fallback, require it from the environment, and default `DEBUG=False` (S1, S14).
2. Protected document download view, private storage, UUID filenames; stop exposing `/media/org_documents` (S2). Re-check the accreditation page links (S6).
3. `@require_POST` (plus forms with a CSRF token) on delete, toggle, join, leave, submit, mark-read and logout (S4).
4. Fix the slug generation DoS (S5) and add a DB-level guard (non-empty, unique).
5. Provision a working production Postgres and fix the `ssl_require` fallback (S3). Set `STATIC_ROOT` + WhiteNoise, add gunicorn, and enable HTTPS settings (HSTS, secure cookies, SSL redirect, `CSRF_TRUSTED_ORIGINS`) (S15).
6. Upgrade to Django 5.2 LTS. Convert `requirements.txt` to UTF-8, split it, pin it, and run `pip-audit` (S17).

**P1 — first sprint**
7. Introduce ModelForms for every write path; validate choices, numbers, dates and sizes (S12, S13, S21).
8. Centralize org permissions (`permissions.py` + decorator/mixin) and apply membership checks to accreditation, projects and KPI read views (S6, §5.1).
9. Accreditation service with an explicit state machine; create submissions only on officer POST; add unique constraints (S7, S8, P6).
10. Org creation should start as `Pending` and require SSO approval (or be restricted to SSO). Limit the task assignee to org members, and enforce President invariants (S11).
11. Login throttling (django-axes) and audit logging; replace `print` with `logging` (S10, S20).
12. Content-type and magic-byte validation plus Pillow verification on uploads; drop legacy Office formats (S9).
13. Replace user-FK `CASCADE` with `SET_NULL`/`PROTECT` and deactivate users instead of deleting them (S18).
14. Commit the missing `kpi` migration and add `makemigrations --check` to CI.

**P2 — before scaling / hardening**
15. Test suite (permission matrix, forms, services) plus CI pipeline, pre-commit and ruff.
16. Fix the N+1s (documents, KPI), add pagination everywhere, merge aggregates, add composite indexes, and trim the context-processor queries and the profile-save signal (P1–P6).
17. Front-end: extract the inline CSS, delete empty JS/CSS, use ManifestStaticFilesStorage, self-host or add SRI to CDN assets, and use mobile card layouts for wide tables (P7).
18. Split the SSO role from `is_staff`, move and restrict admin, and add CSP via `django-csp` (S16, S15).
19. Restructure: merge the accounts apps, add services and forms modules, and split settings (§4).
20. Repo hygiene: remove `media/` and PII from git, delete the stale `..\models.py` and the nested empty parent repo, move `generate_presentation.py`/`.pptx` out of the app, fix misleading comments and `MAILERS`, and add a README and `.env.example` (S24, §4).

---
*Artifacts:* probe script `scratchpad/tech_verify.py`, results `scratchpad/reports/tech_verify_results.json`, query profiler `scratchpad/perf_probe.py` / `perf_scale.py`, screenshots `scratchpad/pw/tech_shots/`. Destructive probes (slug DoS, Approved→Submitted, SSO-approve-Draft, invalid email) ran only on a temporary copy of the DB, which was then deleted. All TECHQA rows created on the shared DB were removed, and icpep_pres's profile image was reset to empty.
