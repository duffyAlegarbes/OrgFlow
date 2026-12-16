# OrgFlow review: Supreme Student Government (SSG) perspective

Reviewer persona: SSG President, CIT-U. Date: 2026-12-16. App: http://127.0.0.1:8765. Code: `c:\DUFFY\OrgFlow\OrgFlow` (read-only).
Screenshots: `C:\Users\duff\AppData\Local\Temp\claude\s\581237602983\scratchpad\pw\ssg_shots\` (d_* = desktop 1440px, mobile_* = iPhone 13).
Scripts: `...\scratchpad\pw\ssg_flow.js`, `ssg_flow2.js`, `ssg_flow3.js`.

Test data I created (not deleted): user `ssg_pres_98356`; org "Supreme Student Government 98356" (slug `supreme-student-government-98356`); 2 posts on the feed; project #19 "Intramurals 2027"; 1 income entry (PHP 250,000); `icpep_pres` joined SSG and became its President (handover test); `pice_mem` created a second org called "Supreme Student Government CIT-U" (impersonation test).

---

## 1. Experience walkthrough

1. **Register** (`/register/`): the stock Django `UserCreationForm` asks only for username and password (`apps/register/views.py:11`). It does not ask for a name, student ID, email, college or year level. After registering I was sent to login, not logged in automatically.
2. **Create "Supreme Student Government"** (`/organizations/create/`): there was no approval step. The org went **live and Active right away**, and I became President (`apps/organizations/views.py:91-108`; the model default is also `status='Active'`, `models.py:27`). See `d_org_detail.png`. The detail page shows "Official Status: Active" even though the org has no accreditation. In the directory, SSG appears as one more card under the "Leadership" category, with no badge or other distinction (`mobile__organizations_search_Supreme.png`).
3. **Anyone can claim to be the SSG**: `pice_mem`, a general member of PICE, created "Supreme Student Government CIT-U" with acronym SSG. It went live at once. The directory now lists two SSGs side by side (`d_dir_two_ssg.png`). The only duplicate check is an exact, case-insensitive name match (`views.py:80`).
4. **Dashboard** (`/`, `d_home.png`): this is a clean per-org workspace with Projects, Documents, KPI, Budget, Roster and Accreditation. It has no campus-wide view: no list of all orgs' events, KPIs or compliance. The balance shows as "PHP250000.00" with no thousands separator.
5. **Announcement** (`/posts/create/`): I published "SSG: Campus-wide General Assembly Dec 20" as an Official Announcement. It went onto the shared feed and looks exactly like any club's post (`d_feed.png`). It cannot be pinned, has no audience targeting and has no event date. **No one was notified.** `icpep_pres`'s inbox showed only its accreditation notice. Posts never create Notification rows; the only notifications in the codebase are at `organizations/views.py:203,213`, `projects/views.py:186` and `accreditation/views.py:197`.
6. **Partnership call** ("Call for co-organizers: Intramurals 2027"): this is a post with a "Looking to partner with" category and a **mailto: "Contact SSG"** button (`templates/posts/feed.html:164`). Orgs cannot accept, apply or respond in the app, and the SSG cannot see who is interested. The only status values are Open and Closed (`posts/models.py:24-27`).
7. **Project** "Intramurals 2027" (10–14 Feb 2027, PHP 150,000 budget): created immediately with no proposal review, endorsement or SSO approval (`projects/views.py:104`). The budget field is free-form. No campus calendar exists, so there is no way to see clashes with other orgs' events on those dates.
8. **Finance ledger** (`/finance/org/<slug>/`): I recorded PHP 250,000 "SSG Fee Collection". It was a single officer entry with no receipt upload, no second approval and no audit trail (`finance/views.py:94`). A President can delete any entry without a trace (`finance/views.py:121-133`). The ledger is visible **only to active members of that org** (`finance/views.py:19-21`). The students who paid the SSG fee cannot see it unless they "join" the SSG. On mobile, the transaction table is cut off on the right (`mobile__finance_org_...png`).
9. **KPI** (`/kpi/org/<slug>/`, `d_kpi.png`): three SSO-defined agenda pillars for 2026-2027. Officers type a metric and target, then later type an "achieved" number with no evidence and no date. Any logged-in user can view any org's KPI page; I confirmed this as a non-member. That page is the only cross-org visibility, and it shows one org at a time. Neither the SSO nor the SSG has a consolidated roll-up of all orgs' KPIs.
10. **SSO pages** as the SSG: `/kpi/sso/agendas/` and `/accreditation/sso/` are `is_staff`-only (`kpi/views.py:151`, `accreditation/views.py:147`). I was silently redirected to the dashboard. The "Access restricted" error did not appear there; it showed up three page loads later on an unrelated ICpEP page, because `home.html` does not render Django messages (only 20 other templates do).
11. **Officer turnover** (`/organizations/<slug>/manage-members/`): `icpep_pres` joined the SSG. I approved the request and promoted them to President, then demoted myself to Member (`ssg_flow3.js`). The handover worked, but:
    - The new President got only "Welcome! Your request to join ... approved". Nothing told them they are now SSG President.
    - The outgoing President stays a Member and keeps read access to the ledger and private documents.
    - Nothing records the term, the academic year or who held office.
    - Any President can make anyone President on the spot (`organizations/views.py:186-191`). No election record, no SSO confirmation, and nothing stops the last President from demoting themselves and leaving the org with no President.
    - "Founded By" still shows the original creator.
12. **Notifications** (`/notifications/`): the SSG president received nothing when `icpep_pres` asked to join; officers are not notified of join requests. The Settings toggle "Email notifications" is stored but never used; no `send_mail` exists anywhere.
13. **Mobile**: no horizontal overflow on any page I checked (`shot.js` reported 0 px). Pages are very long: the hero banners and the footer take most of the screen (`mobile__finance...png` is 5,082 px tall for one transaction). The feed has no pagination. Main actions sit behind the hamburger menu, and the notification bell is not visible on the collapsed mobile header.

## 2. Problems

| # | Severity | Problem | Evidence |
|---|---|---|---|
| P1 | **Critical** | Any user can create an org that goes live as "Active" with no review. Anyone can impersonate the SSG (or any org) and publish "Official Announcements" under that name. | `organizations/views.py:91-100`, `d_dir_two_ssg.png` (two SSGs live) |
| P2 | **Critical** | The system has no concept of the SSG, so it has no governance role: no endorsement, no oversight view, no campus-wide announcement power. The SSG is just one more club. | `OrganizationMembership.ROLE_CHOICES` (`organizations/models.py:51-56`); SSO pages gated only by `is_staff` |
| P3 | **High** | Announcements reach no one. Posts create no notifications, have no targeting or pinning, and the email toggle does nothing. | `posts/views.py:116-133`, `icpep_pres` inbox after SSG post; `user_settings/models.py:7` unused |
| P4 | **High** | No campus calendar or conflict detection. Projects have dates, but there is no cross-org view; two orgs can book the same day or venue without knowing. Projects have no venue field. | `projects/models.py:11-13`; no calendar URL in any `urls.py` |
| P5 | **High** | Finance is not auditable. Single-entry records with no receipts or approvals, hard deletes, no liquidation, and a free-text budget that is never approved. Students who pay fees cannot see the ledger. | `finance/views.py:19-21, 94-104, 121-133`; `projects/views.py:98` |
| P6 | **High** | Officer turnover is unmanaged: no terms or academic-year rosters, no election record, no SSO/COMELEC confirmation, outgoing officers keep access, and an org can be left without a President. | `organizations/views.py:186-191`; handover test in `ssg_flow3.js` |
| P7 | **High** | No consolidated KPI or agenda view across orgs, for the SSO or the SSG. "Achieved" values have no evidence or date. Deleting an agenda cascade-deletes every org's KPI targets. | `kpi/views.py:34-78`; `kpi/models.py:15` (`on_delete=CASCADE`); `kpi/views.py:174-179` |
| P8 | **Medium** | Partnership requests are just a mailto link: no in-app response, no list of interested orgs, no "joint event" with co-hosts. | `templates/posts/feed.html:160-166`; `posts/models.py:23-31` |
| P9 | **Medium** | No student-voice tools: no feedback, surveys, polls, petitions or event evaluations. | No such app in `apps/` |
| P10 | **Medium** | Officers get no notification when someone requests to join; they must check the roster themselves. | `organizations/views.py:123-139` |
| P11 | **Medium** | Flash messages do not render on the dashboard, so permission errors are swallowed and then appear later on an unrelated page. | `templates/home/home.html` lacks a messages loop; my SSO-page test |
| P12 | **Medium** | Registration captures no real identity (name, student ID, school email, college), so rosters show only usernames. | `register/views.py:11` |
| P13 | **Medium** | Project and KPI pages of any org are visible to any logged-in user; finance is members-only. Neither choice is configurable. Members of every org can see a pending applicant's projects and KPIs. | `projects/views.py:12-36`, `kpi/views.py:34-41`; tested as `icpep_pres` while pending |
| P14 | **Low** | Money has no thousands separators ("PHP250000.00"). | `home.html:315`, `d_home.png`, mobile ledger |
| P15 | **Low** | Mobile pages are very long: large hero blocks and a big footer on every page, and the feed has no pagination. | `mobile__*.png` heights (3,800–5,000 px) |
| P16 | **Low** | `activity_add_view` can assign a task to any user ID, not just members. `post_type` is not validated against the allowed choices. | `projects/views.py:173-174`; `posts/views.py:103` |

## 3. Redundant or confusing features

- **"Official Announcement" vs "General Post" vs "Event Update"** look almost the same on the feed, and any officer of any club can label a post "Official". The SSG cannot be told apart from a chapter.
- **Org "Status: Active"** (directory) and **"Accreditation: Approved"** (SSO) are separate and unrelated. An unaccredited org shows as "Active", and students will read that as recognized.
- **Budget in two places**: `Project.budget_allocated` (free text, never approved) and the ledger (actual entries). Neither is a proposal or a liquidation.
- **"Adviser" is an org role**, yet advisers sign off nothing. **"Founded By"** is shown permanently even after handovers.
- **The KPI page says "contributes to your accreditation score"**, but accreditation does not read KPIs (`kpi/dashboard.html` banner vs `accreditation/views.py`).
- **Leave vs. demote**: a President cannot "Leave" as the sole President, but can demote themselves to Member through the role dropdown and achieve the same result.

## 4. Recommended features, and how to model the SSG

### 4a. Modelling the SSG

- Add `Organization.org_type` with values `Chapter | College Council | SSG | Publication`, plus a `is_system`/`is_verified` flag that only the SSO can set. Make the SSG a single, staff-provisioned org that users cannot create.
- Add **scoped governance permissions** instead of overloading `is_staff`: a `GovernanceRole(user, scope=SSG|SSO|COMELEC|Council(college), term)` table. SSG officers get read access across orgs (calendar, KPI roll-up, compliance status, public financial summaries), but they do not get SSO's approve/reject power.
- **Endorsement step** in workflows: for project proposals, campus-wide events and budget requests, use Submitted → *SSG Endorsed* (or Returned with comments) → SSO Approved. SSO can configure which workflows need SSG endorsement. Show an "Endorsed by SSG" badge.
- **Verified badge** on SSG and SSO posts, plus the ability to **pin** posts and **target** them (all students, all presidents, a college, a category). Targeted posts should create notifications and optional email.

### 4b. Feature set

1. **Campus calendar**: projects or events with date, time, venue and expected attendees; a month and agenda view across all orgs; conflict warnings when a venue or date overlaps; a "blackout dates" layer (exams, SSG events) set by SSG/SSO.
2. **Joint events and partnership workflow**: replace mailto with "Express interest". The requesting org accepts co-hosts, and the event then appears under every co-host with shared tasks.
3. **Budget lifecycle**: Budget Proposal (line items) → adviser and treasurer sign-off → SSG endorsement for SSG-funded items → SSO approval → disbursement → **Liquidation** with receipt uploads, variance reporting and a deadline. Use soft deletes, keep an audit log, and require two people for entries above a threshold.
4. **Public financial transparency**: a per-org public summary (fees collected, totals by category, liquidation status), visible to all students, while line items stay member-only. Show the SSG's fund allocations to orgs.
5. **Terms and elections**: an `OfficerTerm(user, org, position, academic_year, start, end)` record. Add an "End of term" wizard that transfers the Presidency, archives the outgoing officers' access, and produces a handover checklist (documents, balance, pending tasks). Optionally record elections, with results certified by COMELEC or SSO. Prevent a zero-President state.
6. **Consolidated agenda dashboard** for SSG and SSO: every org's KPIs grouped by agenda pillar and academic year, with filters, CSV export and "orgs with no targets" alerts. Require evidence (a document or photo) for achieved values. Use `PROTECT` or archiving instead of cascade-deleting agendas.
7. **Student voice**: surveys and polls (SSG-wide or per org), post-event evaluations, an anonymous feedback and concerns inbox routed to SSG committees with status tracking, and petitions.
8. **Notifications**: notify officers of join requests, target announcements, and send deadline reminders (accreditation, liquidation). Actually send email or push, or remove the email toggle.
9. **Identity at registration**: full name, student ID, school email (verified), college and year. This is needed for elections, surveys and fee transparency.

### 4c. Mobile for busy leaders

- Show an "Action inbox" at the top of the dashboard: join requests, endorsements waiting, liquidations due.
- Use a compact header with the notification bell visible, collapse hero banners on small screens, use card layouts instead of tables for the ledger on mobile, paginate the feed, and add a sticky "+ Post / + Event" button.

## 5. Top 5 priorities

1. **Lock down org creation and add a verified SSG.** New orgs should start as Pending until the SSO approves them. Add an `org_type` that only staff can set and a verified badge, so no one can impersonate the SSG. (P1, P2)
2. **Add SSG governance roles and endorsement.** Give the SSG read-only oversight across orgs and an optional endorsement step before SSO approval for events and budgets. (P2, P7)
3. **Build a campus calendar with conflict detection and real joint-event and partnership workflows.** (P4, P8)
4. **Make announcements and notifications real.** Add pinned, targeted official posts and notifications for posts and join requests, and either send email or remove the toggle. (P3, P10, P11)
5. **Add finance and turnover accountability.** Build the budget proposal → liquidation flow with receipts and an audit log, public financial summaries for students, and officer terms with an end-of-year handover wizard. (P5, P6)
