# OrgFlow — Full Improvement Plan

*Compiled 2026-12-16 from five role-based reviews of the running app (desktop 1440×900 + iPhone 13), plus code audit.*
*Full evidence per reviewer: [docs/reviews/](reviews/) — `university_admin.md`, `technical_supervisor.md`, `student_success_office.md`, `student_government.md`, `regular_student.md`.*

**Ground rules for this plan:** every existing feature is kept (see §8 feature map); redundant pieces are merged rather than removed; each phase ends shippable with tests.

---

## Status of Phases 0–4 (checked 2026-12-25)

Phases 0–4 are merged. This was a spot check of the code plus the full test suite, not a line-by-line audit. Phase 5 status is in §9.
Sections 1–7 below describe the app as it was on 2026-12-16.

| Item | Status |
|---|---|
| A1 secret key | Settings now refuse to start without `SECRET_KEY`. Rotation on deployments: not confirmed |
| A2 database | Supabase project answers again and its tables exist. Django's own connection was not tested |
| A3 personal files | No longer tracked, still in git history (§11, question 5) |
| S10 hardening | Done except a site-wide Content Security Policy |
| 5.1 Organization lifecycle | Approval flow done. Missing: a screen for SSO to set an approved org Inactive, and a Probation status |
| 5.2 Adviser role | Can endorse events. Missing: endorsing accreditation and budgets |
| 5.3 Accreditation workflow | State machine, timeline, deadlines and reminders done. Missing: requirements tied to document categories, comments per requirement |
| 5.5 Privacy | Audit log, soft delete, consent and privacy notice (`/privacy/`) done. Missing: retention periods and a real contact address, both for the school to decide |

---

## 1. Verdict in one paragraph

OrgFlow looks polished and is fast (pages 85–270 ms, no console errors, no page-level horizontal scroll on mobile, no XSS found). But it is **not production-ready**: the secret key is effectively public, private org documents download without login, state changes happen on plain GET links, the accreditation workflow isn't enforced server-side, and anyone can create an instantly-"Active" organization — including a fake "Supreme Student Government" (all five reviewers hit this independently). Structurally the app has 13 apps for ~2,000 LOC, no forms, ~25 copy-pasted permission checks, 0 tests, and no deploy path. Governance concepts the institution needs — SSO as a real role, Adviser, SSG, academic years, audit trail, exports — are missing.

---

## 2. Do-now actions (outside code, owner: you)

| # | Action | Why |
|---|---|---|
| A1 | **Rotate `SECRET_KEY`** in `.env` and every deployment | The `.env` key is byte-identical to the `django-insecure-…` fallback committed in `orgflow_config/settings.py:21-24` → anyone with repo access can forge sessions (verified). |
| A2 | **Restore or re-provision the database** | Supabase pooler answers `tenant/user … not found` — project likely paused/deleted. The SQLite fallback also crashes (`ssl_require=True` → `sslmode` passed to SQLite). The app can't start on its own settings today. |
| A3 | **Remove personal files from git** (`media/org_documents/Apriori_Algorithm_ALEGARBES_MACADANGDANG.pdf`, `media/profile/IMG_6391_copy.jpg`, all of `media/`) and decide whether to purge history | Personal data in the repo; RA 10173 concern. |
| A4 | Decide what to do with stray files: `c:\DUFFY\OrgFlow\models.py` (stale copy outside the repo), the empty parent git repo at `c:\DUFFY\OrgFlow`, `generate_presentation.py` + `OrgFlow_Presentation.pptx` | Confusing duplicates; parent repo wraps the real one. |

---

## 3. Phase 0 — Security blockers (before anyone else uses it)

| ID | Fix | Evidence | Found by |
|---|---|---|---|
| S1 | Require `SECRET_KEY` from env (no fallback); `DEBUG` defaults to **False** | `settings.py:21-27`; DEBUG page leaks URL list on `/does-not-exist/` | Tech, Student |
| S2 | **Protected document downloads**: private storage, UUID filenames, `documents:download` view that checks membership / SSO role / `is_public`; stop serving `/media/org_documents/` | Anonymous `GET /media/org_documents/icpep_financial_plan.txt` → 200; accreditation page shows private file links to non-members (`accreditation/views.py:56`) | All 5 |
| S3 | **POST-only for every state change** (`@require_POST` + CSRF forms): document/post delete, activity toggle, join, leave, submit, mark-read, logout | All verified to work on bare GET; GET `/accreditation/org/<slug>/submit/` reverted an Approved submission | Tech, Admin, Student |
| S4 | **Stop creating submissions on page view**; accreditation pages restricted to org officers + SSO | `accreditation/views.py:34-37` — viewer becomes "submitted_by" (SSO got its own approval notice) | Admin, SSO, Tech |
| S5 | **Fix slug DoS**: org named `!!!` gets empty slug → `/organizations/` 500s for everyone; punctuation collisions 500 | `organizations/models.py` slug generation | Tech |
| S6 | **Content-based upload validation** (magic bytes / Pillow verify), size limits, reject HTML/JS disguised as images | `.png`-renamed HTML accepted and served | Tech, Student |
| S7 | **Login rate limiting** (django-axes) | 25 bad passwords then success, no lockout | Tech |
| S8 | **Validate all input via forms** — bogus enum values (`Refund` silently excluded from totals), `NaN`/`1e20`/bad dates → 500 | `finance/views.py:74-77`, `kpi/views.py:72-116`, `projects/views.py:98,144` | Tech |
| S9 | Org-scope cross-checks: officers can assign tasks to / notify users outside their org; President can demote the last President; post author keeps edit rights after losing office | `organizations/views.py:186-191`, `posts/views.py:115-165` | Tech, SSG |
| S10 | Transport/session hardening: HSTS, SSL redirect, secure cookies, `CSRF_TRUSTED_ORIGINS`, shorter session + idle timeout, CSP, SRI on CDN assets, move `/admin/` off default path | `check --deploy` → 5 warnings | Tech |
| S11 | `on_delete` audit: user deletion must not cascade-delete org documents, posts, accreditation records (`SET_NULL`/`PROTECT`; deactivate users instead) | `documents/models.py:16`, `accreditation/models.py:35,46` | Tech, Admin |
| S12 | Remove `print()` of form errors/usernames (`login/views.py:17`, `register/views.py:17`); add structured `LOGGING` | | Tech |
| S13 | Guard `seed_orgflow` against production (refuse unless `DEBUG` or `--force`), no shared printed password | `seed_orgflow.py:313,333` | Tech |

**Exit criteria:** permission-matrix test suite (anonymous / non-member / member / officer / president / SSO × every URL × GET/POST) green; `check --deploy` clean.

---

## 4. Phase 1 — Foundation, structure & tooling

### 4.1 Target structure (13 apps → 10)

```
OrgFlow/
├── README.md  .env.example  pyproject.toml  .pre-commit-config.yaml
├── requirements/{base,dev,prod}.txt         # UTF-8 (current file is UTF-16)
├── .github/workflows/ci.yml                 # ruff, makemigrations --check, check --deploy, pytest+coverage, pip-audit
├── Dockerfile / Procfile                    # gunicorn
├── config/settings/{base,dev,prod,test}.py  # replaces orgflow_config/settings.py
├── apps/
│   ├── core/           # ← home; dashboards, base mixins, pagination, error views, healthcheck
│   ├── accounts/       # ← login + register + profile + user_settings (merged)
│   ├── organizations/  # + permissions.py, services.py, roles as TextChoices
│   ├── documents/      # + protected download view, validators
│   ├── projects/  finance/  accreditation/  kpi/  posts/  notifications/
│   └── audit/          # NEW: AuditLog (see Phase 2)
├── templates/partials/ # _card, _table_or_cards, _pagination, _member_row, _status_badge
├── static/             # one base stylesheet + page modules; no empty files
├── scripts/            # generate_presentation.py (or out of repo)
└── docs/
```

### 4.2 Code-level consolidation

| Redundancy today | Replace with |
|---|---|
| Membership/role check copy-pasted ~25× | `organizations/permissions.py`: `get_membership()`, `@org_member_required(officer=True)`, `Membership.is_officer`; `Role`/`MembershipStatus` `TextChoices` |
| `get_object_or_404(Organization…)` + membership fetch in every org view | One decorator injecting `org` + `membership` |
| Manual `request.POST.get()` everywhere (no `forms.py` at all) | `ModelForm`s per app — also closes S8 |
| Balance computed separately in `home/views.py:45-47`, `finance/views.py:27-29` | `FinancialTransaction.objects.balance_for(org)` single aggregate |
| `is_staff` SSO gate ×4 | `@permission_required` on an `SSO` group |
| Notification creation inlined ×4; `email_notifications` stored but never used | `notifications.services.notify()` honouring preferences + email |
| Accreditation transitions inline in views | `accreditation/services.py` state machine |
| 13 CSS + 13 JS per-app files (one empty), 460 lines inline CSS in `base.html`, ~20 inline `<style>` blocks | `base.css` + a few page modules, collected & hashed |
| `MAILERS` (not a Django setting) | Real `EMAIL_BACKEND` config |
| `login_url='login:login'` on every decorator | Rely on `LOGIN_URL` |

### 4.3 Platform

- **Upgrade Django 4.2 → 5.2 LTS** (4.2 stopped getting security patches in April 2026).
- Fix migration drift (`makemigrations --check` wants a `kpi` migration).
- `STATIC_ROOT` + WhiteNoise (`collectstatic` currently crashes); gunicorn; health endpoint; Sentry (optional).
- Timezone `Asia/Manila`.
- Tests: pytest-django + factory-boy; target ≥70% coverage on views/services. Today: 0 tests.

---

## 5. Phase 2 — Governance & workflow correctness

### 5.1 Organization lifecycle
- New orgs start **Pending**; SSO approves to make them Active. Separate **"Active" (operating)** from **"Accredited" (this cycle)**.
- **Org type** set only by staff (Academic, Leadership, … , *Student Government*); one verified SSG with a badge; name/acronym uniqueness prevents impersonation.
- Add **College/Department** to orgs.
- Rejected accreditation → org can be set Inactive/Probation per policy.

### 5.2 Roles (replace `is_staff`-as-SSO)

| Role | Scope |
|---|---|
| Student / Member / Officer / President | as today, with role invariants (≥1 President, no self-demotion of last President) |
| **Adviser** (faculty) | endorse their org's accreditation, proposals, budgets |
| **SSG Officer** | read-only campus oversight (calendar, KPI rollups, compliance, public finance summaries); optional endorsement step for campus events/budgets |
| **SSO Staff** | review/approve accreditation, orgs, proposals; read org finance & private docs |
| **Dean / Admin viewer** | dashboards & exports, read-only |
| **IT Admin** | the only `is_staff` / `/admin/` users |

### 5.3 Accreditation workflow
- Server-enforced state machine: `Draft → Submitted → Under Review → (Requires Revision → Submitted) → Approved | Rejected`. No approving Drafts or incomplete packages; Approved can't be reopened by officers; unknown `action` values rejected.
- Remarks **required** for revision/rejection; **decision timeline** (each transition with actor, timestamp, remarks) instead of one overwritten field; per-requirement comments.
- Requirements tied to **document categories**; reviewed files **frozen** (snapshot) so repository deletes can't alter a submitted package.
- Cycle **deadlines**, automatic reminders; desk lists **all orgs incl. "Not Started"**.
- Notifications: SSO on submission; **all officers + adviser** on decisions, with remarks + link; email.
- Deleting a requirement/agenda must not erase past records (soft-delete / archive; freeze closed cycles).

### 5.4 Academic year & turnover
- First-class `AcademicYear`/`Term`; officer **terms**; **handover wizard** at year end (outgoing officers lose finance access, incoming notified); history per year.

### 5.5 Audit & data protection (RA 10173)
- `AuditLog` for finance entries, role changes, document changes, accreditation decisions; soft-delete for ledger entries & documents.
- Privacy notice + consent at registration; data retention policy; member rosters visible to members/SSO only; real contact email in footer.

---

## 6. Phase 3 — UX, mobile & accessibility

**Bugs to fix**
- Profile shows literal text `alert-success` (`profile.html:28`); every user labeled "Student Officer" (`profile.html:76`).
- Login ignores `?next=`; register/login wipe username on error; password errors mislabeled "Password confirmation".
- Errors render as green success alerts on SSO desk; dashboard swallows flash messages (they surface pages later).
- Peso amounts lack thousands separators (`₱250000.00`).
- Non-members see org tool buttons that bounce them back; decorative tiles look clickable.
- Staff land on the student welcome screen with "Register Organization".

**Mobile**
- Tables → stacked cards below 576 px (Finance hides Amount, Documents/Accreditation hide actions, SSO desk hides Status/Review, Manage Members hides actions).
- Login form sits a full screen below the marketing hero — put the form first on mobile.
- Pagination for feed, documents, notifications, directory (mobile pages are 3,800–5,000 px).
- Org names truncated on directory cards.

**Accessibility**
- 16 px inputs (iOS zoom), 44 px tap targets, labels on search/filter inputs & settings switches, alt text on logos, visible focus outlines, skip link, keyboard-reachable avatar upload.
- Dark mode: fix 1.05:1 "Looking to Partner With" boxes, gold-on-gold pending badge, ~1.7:1 maroon links; audit every page.

**Wording**
- Officer-centric language shown to regular students; footer duplicates nav.

---

## 7. Phase 4 — Efficiency

| Issue | Fix |
|---|---|
| Documents list N+1 (13 → 93 queries with +40 docs) | `select_related('uploaded_by', …)` |
| KPI dashboard N+1 (2 queries per agenda) | `prefetch_related` + annotate |
| No pagination anywhere (feed 184 KB at 49 posts) | Paginator on all lists |
| 2 context-processor queries on every request | Cache per request / fold into one |
| Income/expense totals as separate queries, duplicated | Single `aggregate()` with conditional `Sum` |
| Missing composite indexes; no unique constraint on (org, cycle) submission | Add `Meta.indexes` / `UniqueConstraint` |
| 460 lines inline CSS per page; 26 per-app asset files | Bundled hashed static via WhiteNoise, long cache headers |
| Google Fonts / jsDelivr third-party loads | Self-host (also privacy) |

---

## 8. Feature map — everything kept, what changes

| Current feature | Kept? | Adjustment |
|---|---|---|
| Login / Register / Profile / Settings | ✅ | Merged into `accounts`; add email, student ID, password reset, `?next=` |
| Home dashboard | ✅ | Role-aware (student / officer / SSO / admin variants) |
| Org directory, detail, create, join/leave, manage members | ✅ | Pending-approval for new orgs; POST actions; cancel pending request; join-request notifications to officers |
| Documents repository | ✅ | Protected downloads, categories linked to requirements, soft-delete |
| Projects & activities | ✅ | Venue + campus calendar; optional activity-proposal approval |
| Finance ledger | ✅ | Validated forms, receipts, audit log, soft-delete; SSO/SSG read-only; optional public summary |
| Accreditation (org + SSO desk + cycles + review) | ✅ | State machine, timeline, deadlines, reminders, all-orgs queue, exports, mobile cards |
| KPI & student agendas | ✅ | Cross-org rollup; evidence on "achieved", confirmed by SSO (done); remove false "accreditation score" claim (or implement it) |
| Posts / partnerships feed | ✅ | Pagination; official/pinned announcements restricted to SSO/SSG; real partnership requests instead of `mailto` |
| Notifications | ✅ | Link to the item; email delivery honouring the existing toggle; POST mark-read |
| Dark mode | ✅ | Contrast fixes across all pages |
| `seed_orgflow` demo data | ✅ | Production guard |
| Django admin | ✅ | IT-only, non-default path |

---

## 9. Phase 5 — New features recommended by the reviewers

Ranked by how many roles asked for it and dependency order.

| Feature | Requested by | Status |
|---|---|---|
| Admin/SSO analytics dashboard | Admin, SSO | Done: `/reports/sso/` |
| Exports | Admin, SSO | Done as CSV (orgs, ledger, roster, KPI, attendance, surveys) and a printable recognition certificate |
| Campus events calendar with conflict warnings and blackout dates | SSG, Student | Done: `/events/` |
| Event proposal approval | SSO, Admin, SSG | Done; adviser and SSG endorsement are optional |
| Budget proposal and liquidation with receipts | SSG, Admin | Done; approved expenses are not copied to the ledger automatically |
| Announcements: targeted, pinned, notifying | SSG | Done |
| Partnership workflow | SSG | Done; email kept as a second option |
| Email notifications and password reset | All | Done, with email confirmation links. `REQUIRE_VERIFIED_EMAIL=True` makes confirmation mandatory |
| My Tasks | Student | Done, with due dates and daily reminders (`send_task_reminders`) |
| Follow an org without joining | Student | Done |
| Surveys and feedback | SSG | Done, plus petitions at `/petitions/` (reviewed by SSG or SSO before they open) |
| QR attendance check-in | Student | Done |
| Interested and comments on posts | Student | Done |
| Read-only analytics for administration and SSG | Admin, SSG | Done; SSG does not see finances |
| Year-end presidency handover | SSG, SSO | Done, on Manage Members |

---

## 10. Suggested sequencing

| Phase | Content | Rough size |
|---|---|---|
| 0 | Do-now actions + Security blockers (S1–S13) + permission-matrix tests | 1–2 weeks |
| 1 | Restructure, forms, permission helpers, Django 5.2, settings split, CI, deploy path | 2–3 weeks |
| 2 | Org lifecycle, roles, accreditation state machine, academic year, audit log, privacy | 3–4 weeks |
| 3 | UX bugs, mobile cards, accessibility, dark mode | 1–2 weeks (can run parallel to 2) |
| 4 | Efficiency | ~1 week (mostly falls out of Phase 1 refactor) |
| 5 | New features, top of the list first | ongoing |

## 11. Decisions needed from you

1. **Hosting & DB**: revive Supabase, or move to another Postgres/host? (Determines storage for private documents too.)
2. **Approval chain**: should SSG endorsement and Adviser endorsement be mandatory steps before SSO, or optional?
3. **Finance transparency**: should regular students see a public finance summary of orgs?
4. **Registration**: restrict sign-up to `@cit.edu` emails?
5. **Git history**: purge personal files from history (requires force-push), or just remove going forward?

---

## Appendix — test data left in the local review database

Reviews ran against a disposable SQLite copy (not your Supabase DB). Reviewers created test orgs ("ZZ Audit Test Society 9420", "Supreme Student Government 98356", "Supreme Student Government CIT-U", "QA SSO Test Cycle"), accounts (`ssg_pres_98356`, `newstud77269`), and changed some accreditation statuses. None of this touched your real data or project files.
