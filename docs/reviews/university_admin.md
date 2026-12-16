# OrgFlow: University Administrator Review (VP Academic/Student Affairs view)

Reviewer persona: university administrator responsible for student organizations (CHED compliance, RA 10173 Data Privacy Act, institutional oversight).
Tested 2026-12-16 against http://127.0.0.1:8765 as `sso_admin` (staff), `wildcat_applicant` (student) and an anonymous visitor, on desktop (1440px) and mobile (iPhone 13). Code read from `c:\DUFFY\OrgFlow\OrgFlow`. No project files were changed.
Screenshots: `C:/Users/duff/AppData/Local/Temp/claude/s/581237602983/scratchpad/pw/admin_shots/`. Test data I created: org "ZZ Audit Test Society 9420" (slug `zz-audit-test-society-9420`) and its accreditation submission #10.

---

## 1) What works well

- **Branding and look.** The maroon and gold CIT-U style is consistent and looks professional. Headers, cards and badges are clear. The pages I checked had no console errors and no page-level horizontal overflow, on desktop or mobile.
- **The accreditation model makes sense.** Cycle, then requirements (mandatory or optional), then a submission per org per cycle, with documents attached from the org's own repository (`apps/accreditation/models.py`). The checklist in the org workspace (`/accreditation/org/<slug>/`) is easy to read: Mandatory/Optional, Attached/Not attached, and Locked once the package is submitted.
- **SSO can manage cycles and agendas without `/admin/`.** `/accreditation/sso/cycles/` and `/kpi/sso/agendas/` cover the basics, and only one cycle can be active at a time (`sso_cycles_view`).
- **The review page is clear.** It has Reject, Request Revision and Approve buttons and a remarks box (`/accreditation/sso/review/<id>/`). The org's submitter gets a notification when the status changes.
- **Basic role separation within an org.** President, Officer, Member and Adviser exist. Only active officers can see the finance ledger. Only the President or the officer who recorded an item can delete it. Posts check that the author is an officer of the org they post for (`apps/posts/views.py`).
- **Status filter chips** on the SSO desk and the "Requires Revision" loop match how SSO offices actually work.
- **Django admin is registered** for every domain model, with list filters, as a fallback for superusers.

---

## 2) Problems found

### Critical

**C1. Any student can create an organization that is immediately "Active" and recognized, with no SSO vetting.**
`apps/organizations/views.py` `org_create_view` creates the org with `status='Active'` and makes the creator President. I logged in as `wildcat_applicant`, created "ZZ Audit Test Society 9420", and it showed up in the public directory straight away. The SSO desk also already lists unvetted orgs that other testers made the same way ("TECHQA Unvetted Org" by `@psych_mem`, "Supreme Student Government 98356"). The `Pending` org status exists in the model but nothing uses it. Under CHED and university rules, recognition must come from the institution. As it stands, the system lets anyone claim to be an official student organization, including the SSG.

**C2. SSO can "Approve and grant accreditation" to an empty Draft that was never submitted.**
`sso_review_view` (`apps/accreditation/views.py`, around lines 170-205) does not check the submission's current status or whether the mandatory documents are present. I approved submission #10, a Draft with zero documents, and the SSO desk then showed it as **Approved**. A Rejected or Approved submission can also be changed again with no record of the earlier decision. Any unknown `action` value still overwrites `remarks` and `reviewed_by`. Any accreditation status in the system could be challenged in an audit.

**C3. Simply opening an org's accreditation page creates a submission, credited to whoever opened it.**
`org_accreditation_view` calls `get_or_create(... defaults={'submitted_by': request.user, 'status': 'Draft'})` for **any logged-in user**, including non-members and SSO staff. When I visited the new org's page as `sso_admin`, a Draft appeared on the desk with "Submitted By @sso_admin". After my approval, the status notification went to `sso_admin` instead of the org officers. The desk fills up with phantom Drafts, and the "applicant" field cannot be trusted.

**C4. Private org files, including financial plans, can be downloaded by anyone without logging in.**
Uploaded files are served straight from `/media/` (`orgflow_config/urls.py`, `static(settings.MEDIA_URL ...)`). Without logging in, I got HTTP 200 on `/media/org_documents/pice_financial_plan.txt` and `/media/org_documents/pice_cbl_2026.txt`. The `is_public=False` setting only hides the link in the UI. Filenames are easy to guess. This breaks RA 10173 (security of personal and financial data) and the university's own confidentiality rules. Any production setup must serve files only through a permission-checked view.

**C5. There is no audit trail anywhere.**
No model records who changed what or when. `AccreditationSubmission` has no `submitted_at`, `reviewed_at` or status history. `FinancialTransaction` and `Document` rows are **hard-deleted** (`transaction_delete_view`, `document_delete_view`). Role changes and member removals in `manage_members_view` leave no trace. The President can delete any ledger entry. The university cannot reconstruct who approved an accreditation or who removed an expense.

### High

**H1. There is no administrator dashboard or analytics.** When `sso_admin` logs in, `/` shows the student welcome screen: "You are not a member of any student organization yet... Register Organization" (`apps/home/views.py`, screenshot `desktop__.png`). Nowhere can an admin see accreditation rates by status, orgs per college or category, overdue submissions, total funds across orgs, KPI attainment by agenda, or membership counts.

**H2. Administrators cannot see org finances.** As `sso_admin`, opening `/finance/org/<icpep>/` redirects with "Only active organization members can view financial records" (`finance_ledger_view`). Yet the org profile still shows a "Budget & Ledger" button that only leads to that redirect. The same applies to private documents: SSO sees only public files on `/documents/<slug>/` (ICpEP shows 1 file even though its private financial plan is attached to accreditation). Advisers and SSO need read-only oversight of every org's ledger and repository.

**H3. Nothing can be exported.** There is no CSV, Excel or PDF export for the accreditation list, the ledger, the member roster, or KPIs. Reports to CHED and to the President's office would have to be retyped by hand.

**H4. Academic year and term are free text and not linked to anything.** `academic_year` is a free `CharField` in both `AccreditationCycle` and `StudentAgenda`, with no validation (for example "2024-2025" versus "AY 2024–25"). Memberships, officer terms, projects, transactions and KPI targets have **no academic year or term at all**. There is no turnover of officers, no closing of the books each year, and no history per year. The KPI dashboard mixes agendas from every year (`kpi_dashboard_view` uses `StudentAgenda.objects.all()`).

**H5. The role hierarchy is too flat, and the Faculty Adviser has no role in approvals.** Staff permissions are one boolean (`is_staff`) checked separately in each view. There are no SSO Director, SSO Staff, Dean/College, Adviser or Read-only Auditor roles. `sso_admin` gets "You don't have permission to view or edit anything" at `/admin/`. Advisers exist as a membership role but do nothing: they do not endorse accreditation, sign off on finances or approve projects. Under CIT-U and CHED practice, an adviser normally endorses accreditation and financial reports.

**H6. Deleting setup data quietly deletes compliance records.** Deleting a requirement cascades to `SubmittedDocument` rows of every org's submission, including approved ones. Deleting an agenda cascades to every org's KPI targets (`on_delete=CASCADE` in `apps/kpi/models.py` and `apps/accreditation/models.py`). The confirmation dialog warns about this, but past cycles should be **frozen or archived**, not editable. A cycle has no end date or deadline, and the only "close" option is activating another cycle.

**H7. Data privacy (RA 10173) basics are missing.** Registration uses Django's bare `UserCreationForm` (`apps/register/views.py`). There is no institutional email or student ID check, no privacy notice or consent checkbox, no data retention policy, and no way to export or delete one's own data. Member rosters (names and usernames) are visible to every logged-in user on org profiles. The footer shows a placeholder contact, `sso-support@orgflow.edu`, instead of a real CIT-U address and DPO contact.

**H8. The SSO desk on mobile hides the Status and Review columns.** On iPhone 13, `/accreditation/sso/` crops the table at "Stat..." and the Review buttons are off-screen inside a horizontal scroll container (screenshot `mobile__accreditation_sso_.png`). Org names wrap to 6-9 lines each. On a phone, an administrator cannot see statuses or act on them.

### Medium

- **M1. The accreditation submission records too little.** There are no submitted, reviewed or decision timestamps and no feedback per requirement (accept or flag each document). The review page shows "Applicant: @username" with no real name, officer list, adviser or member count. A CHED-style recognition review usually checks officer lists, adviser acceptance, minimum membership, and the previous year's accomplishment and financial reports.
- **M2. "Under Review" is never set by the system.** No action moves a submission into that status, but the filter chip exists. Officers are only blocked from editing in `Submitted` and `Approved` (`attach_document_view`), so they can still change attachments while the SSO reviews them.
- **M3. Status changes are not linked to each other.** Approving an accreditation sets the org to `Active`. Rejecting it, or letting it lapse at the end of a cycle, never makes the org `Inactive`. Orgs not accredited this cycle still look "Active" in the directory.
- **M4. KPI figures are self-reported, have no evidence, and the totals mislead.** Achieved values are typed in by officers (`kpi_target_update_view`) with no supporting document or SSO check. "Overall Institutional Alignment 52%" averages agendas that have no targets as 0%. Individual progress is capped at 100%. The KPI page says "KPI progress directly contributes to your annual SSO accreditation score", but no such score or link exists in the code.
- **M5. There are no colleges or departments.** `Organization` has only `category`. The university cannot filter or report by college (CEA, CCS, CMBA, etc.), assign deans, or scale oversight across colleges.
- **M6. Admins see student actions.** SSO staff see "Join Organization" on every org profile and "Register Organization" on their dashboard. Staff cannot moderate the Campus Feed or partnership posts, even though posts speak for the university publicly.
- **M7. Some state changes are triggered by GET requests.** `document_delete_view` deletes on GET, with no `request.method == 'POST'` check, so a crafted link can delete files. `org_join_view`, `org_leave_view` and `mark_all_read_view` also change data on GET.
- **M8. Projects have no institutional approval.** Activity proposals (`apps/projects`) can move from Draft to Ongoing with no adviser or SSO approval, no off-campus or risk classification, and no post-activity report requirement. Universities normally require approval of student activities.

### Low

- L1. `settings.py` falls back to a hard-coded insecure `SECRET_KEY` and `DEBUG=True`. `TIME_ZONE='UTC'` should be `Asia/Manila`, otherwise dates and deadlines show in the wrong local time.
- L2. Notification emails exist as a preference only. The `email_notifications` setting is stored but no email is ever sent, and the console backend is configured.
- L3. `submit_accreditation_view` uses `get_object_or_404(AccreditationCycle, is_active=True)`. This raises an error if two cycles are marked active through `/admin/`.
- L4. The desk has no search, pagination or sorting. That is fine for 12 orgs, but not for the roughly 100+ orgs across all colleges.
- L5. Validation errors on registration are only `print()`ed to the server console (`apps/register/views.py`).

---

## 3) Redundant or confusing features to adjust

1. **"SSO Accreditation" and "KPIs & Agenda" are separate silos.** The KPI page claims they affect accreditation, but they do not. Either link them (an end-of-year accomplishment report becomes an accreditation requirement) or remove the claim.
2. **The Dashboard for staff.** Replace the student zero-state with an Admin Overview. Staff should not see "Register Organization" or "Join Organization".
3. **Two status fields that drift apart.** `Organization.status` (Active/Pending/Inactive) and `AccreditationSubmission.status` overlap. Show "Accredited for AY 2026-2027" as the visible recognition badge, derived from the submission, instead of a generic "Active".
4. **Three "back" buttons and duplicate navigation** (SSO Desk, Cycles, Agendas each link back to the desk). Use one SSO sub-navigation instead (Overview / Accreditation / Cycles / Agendas / Orgs / Reports / Audit Log).
5. **The "Budget & Ledger" button shown to people who cannot open it.** Hide it, or better, give oversight roles read-only access.
6. **Campus Feed "Partnership Request" as a post type** mixes marketing with governance. Its status (Open/Closed) cannot be managed anywhere in the UI. Make it a separate workflow or simplify it.
7. **Settings toggles that do nothing** ("email notifications", "task reminders") make the system look unfinished. Implement them or remove them.

---

## 4) Recommended new features

1. **Org registration and recognition workflow.** A new org starts as `Pending` and is hidden from the directory. It must name a faculty adviser, who accepts the role in the system, and upload its constitution and by-laws plus an officer list. The SSO approves it, and only then does the org become Active. Each college can also have a dean endorsement step.
2. **Proper accreditation state machine.** Draft, then Submitted (stamped with `submitted_at`, locked), then Under Review (SSO claims the case), then Revision, Approved or Rejected (stamped with `reviewed_at` and reviewer). Require all mandatory items before approval. Add accept/flag decisions per requirement with comments, a cycle `deadline` and `end_date`, automatic reminders, and a printable **Certificate of Recognition** (PDF with reference number and validity period).
3. **Audit log** (django-simple-history or a custom `AuditEvent` model). Log every create, update and delete on submissions, transactions, documents, memberships, roles and cycles. Use soft-delete or void for ledger entries and documents. Give SSO an Audit Log page with filters.
4. **Admin analytics dashboard.** Accreditation funnel by status and college, overdue orgs, orgs without an adviser, membership totals, income, expense and balance per org, and KPI attainment by agenda, with charts and drill-down links.
5. **Exports.** CSV/XLSX for every list (orgs, submissions, ledger, rosters, KPIs) and PDF for the accreditation summary and the annual org report.
6. **Role-based access control.** Add an institution-level `StaffRole` (SSO Director, SSO Officer, Dean/College Coordinator, Adviser, Read-only Auditor) using Django groups and permissions, scoped by college. Give oversight roles read-only access to every org's ledger and private repository.
7. **First-class Academic Year and Term.** An `AcademicYear` model with a single "current AY" setting. Tag cycles, agendas, KPI targets, projects, transactions and officer terms with it. Add a year-end turnover wizard that archives the current officers and elects the new ones, and a historical view for each year.
8. **Data privacy compliance.** Consent checkbox and privacy notice at registration (RA 10173), restriction to CIT-U email addresses (SSO or Microsoft 365 login), student ID field, retention policy (for example, purge or anonymize inactive accounts after N years), self-service data export and deletion request, DPO contact in the footer, and authenticated media serving.
9. **Finance controls.** Receipt or attachment upload for each transaction, adviser approval for expenses above a threshold, end-of-term financial statement auto-generated from the ledger (as an accreditation requirement), and "liquidation" status for projects.
10. **Activity approval.** Project or activity proposals go through adviser and SSO approval before being published or set to Ongoing, with a post-activity report that feeds KPI "achieved" values as evidence.
11. **College/department field** on organizations, and dean visibility for their college's orgs.
12. **Content moderation** for SSO on Campus Feed posts: hide, flag, or require approval for "Official Announcement".

---

## 5) Top 5 priorities

1. **Close the recognition and approval loopholes (C1, C2, C3).** New orgs start as Pending and need SSO approval. Reviews only work on Submitted packages with every mandatory document attached. Stop creating submissions when someone merely views the page, and only let officers start one.
2. **Secure documents and data (C4, H7, M7).** Serve media only through permission-checked views. Make deletes POST-only. Add the RA 10173 consent notice, restrict sign-up to CIT-U accounts, and publish a retention policy.
3. **Add an audit trail and timestamps (C5, M1, H6).** Record submitted, reviewed and decision timestamps plus status history. Keep an audit log for finance, documents and roles. Use soft-deletes. Freeze past cycles.
4. **Build an administrator dashboard with exports and oversight access (H1, H2, H3, H8).** It should show accreditation rates, org health and finances across all orgs, give read-only access to org ledgers and documents, provide CSV/PDF exports, and work on mobile.
5. **Model Academic Year/Term and an institutional role hierarchy (H4, H5, M5).** Add a structured AY, officer terms and turnover, scoping by college, the Adviser's endorsement step, and SSO/Dean/Auditor roles, so the system can scale across all colleges and keep a history across years.
