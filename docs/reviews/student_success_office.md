# OrgFlow: Student Success Office (SSO) Evaluation

Reviewer role: SSO accreditation coordinator, CIT-U. Date: 2026-12-16.
Method: I used the running app at http://127.0.0.1:8765 as `sso_admin` and as org officers (`jpmap_pres`, `iiee_pres`, `iiee_off`, `jahtex_pres`, `psych_pres`, `jpmap_off`, `wildcat_applicant`), on desktop (1440px) and mobile (iPhone 13). I also read the code without changing it.
Screenshots: `C:/Users/duff/AppData/Local/Temp/claude/s/581237602983/scratchpad/pw/sso_shots/`
Scripts: `C:/Users/duff/AppData/Local/Temp/claude/s/581237602983/scratchpad/pw/flowA.js` through `flowD.js`
Code paths below are relative to `c:\DUFFY\OrgFlow\OrgFlow`.

Submission IDs at the start of testing:

| ID | Org | Status |
|---|---|---|
| 1 | JPSME | Approved |
| 2 | PICE | Approved |
| 3 | ACIP | Submitted |
| 4 | IIEE | Under Review |
| 5 | PsychSoc | Approved |
| 6 | ICpEP | Approved |
| 7 | HASBO | Requires Revision |
| 8 | JAHTEX | Submitted |
| 9 | JPMAP | Draft |

Other reviewers later added #10 ZZ Audit Test Society, #11 SSG 98356 and #12 TECHQA Unvetted Org.

Test data I left behind:
- An inactive cycle, "QA SSO Test Cycle (inactive)" (2027-2028), with one requirement.
- IIEE (#4) set to Requires Revision.
- JPMAP (#9) submitted, then Approved.
- PsychSoc (#5) resubmitted, then re-approved.
- A spurious "Submitted" notification sent to `jahtex_pres` by my bogus-action test.

---

## 1. Workflow walkthrough results

| Step | URL | Result |
|---|---|---|
| SSO landing | `/` | **Confusing.** It shows the student welcome: "You are not a member of any student organization yet… Register Organization" (`desktop__.png`). There is no SSO home: no counts, no queue, no deadlines. |
| SSO Desk | `/accreditation/sso/` | Works. A flat table (Org, Cycle, Submitted By, Status, Review) with status filter pills. There is no search, no cycle filter, no submitted/updated dates, no counts per status, no bulk actions and no export. It lists only orgs whose officers have opened the accreditation page. |
| SSO Desk (mobile) | same | The table scrolls sideways inside `.table-responsive`. The Status badge is cut off and the **Review button is off-screen** (`mobile__accreditation_sso_.png`). Org names wrap to 6 or 7 lines. |
| Create cycle | `/accreditation/sso/cycles/` → New Cycle | Works. I created an inactive cycle "QA SSO Test Cycle (inactive)" for 2027-2028 (`flowA_cycles_after.png`). The form has only title, AY and start date: no deadline, end date, description or instructions. AY is free text, so duplicates are allowed. |
| Add requirement | same → Add Requirement | Works. The form has only title and a mandatory toggle: no description, template file, accepted format or document category. There is no edit for a cycle or a requirement, only delete. |
| Review page | `/accreditation/sso/review/1..9/` | Loads. It does **not** show the current status, submission date, history or previous remarks. "Inspect Document" has the `download` attribute, so files download and do not preview. The decision buttons appear for every status, including Draft and already-Approved submissions. |
| Request revision | `/accreditation/sso/review/4/` (IIEE) with remarks | Works. It redirects to the Desk with "Revision requested…". `iiee_pres` got the notification "…status is now 'Requires Revision'", but the notification **does not include the remarks** and does not link to the page. **`iiee_off` got nothing.** The org page shows the remarks and re-enables Replace and Submit (`org_iiee_requires_revision.png`). |
| Approve | `/accreditation/sso/review/9/` (JPMAP) | Works. "Accreditation granted…". The org's `status` is set to Active. `jpmap_pres` was notified and `jpmap_off` was not. |
| Bogus action | POST `action=bogus` to `/accreditation/sso/review/8/` | It was accepted. Remarks were overwritten with empty text, `reviewed_by` was set, and **`jahtex_pres` received "your status is now 'Submitted'"** although nothing had changed. |
| Agendas | `/kpi/sso/agendas/` | Lists 3 pillars, each with a create form and a delete button. There is no edit. Nowhere can the SSO see org KPI targets across orgs. |
| Org side: attach | `/accreditation/org/junior-people-management-of-the-philippines/` as `jpmap_pres` (mobile) | Works with no horizontal overflow. The attach modal lists **every** repository document for every requirement. I attached the *Budget* file to the *Calendar of Projects* requirement without any warning. |
| Org side: submit | same | Works: "submitted successfully to the Student Success Office!" **No notification was sent to the SSO**; the SSO bell had no new item. |
| Resubmit after approval | POST `/accreditation/org/cit-u-psychology-society/submit/` as `psych_pres` | **Status went from Approved to Submitted**, so an approved org can push itself back into the queue. I re-approved it afterwards. |
| Non-member view | `/accreditation/org/health-alliance-student-body-organization/` as `wildcat_applicant` | Returns 200 and shows HASBO's status, the **SSO remarks and links to the accreditation files**. |
| Private files | anonymous `GET /media/org_documents/acip_cbl_2026.txt` | Returns 200 with no login. |
| SSO viewing org finance | `/finance/org/<jpsme>/` | **Blocked**: "Only active organization members can view financial records". The page then offers SSO a "Join Organization" button. |
| SSO viewing org docs | `/documents/<jpsme>/` | Shows only *public* documents (1 of the org's files). |
| SSO viewing projects and KPI | `/projects/org/<slug>/`, `/kpi/org/<slug>/` | Visible one org at a time. There is no cross-org rollup. |
| `/admin/` as `sso_admin` | | "You don't have permission to view or edit anything." `is_staff` gives an empty admin. |
| Notifications as `sso_admin` | `/notifications/` | Holds "SSO Update for ZZ Audit Test Society 9420: Your accreditation status is now 'Approved'". **The SSO was recorded as that org's applicant** (Desk shows `@sso_admin` as "Submitted By" for #10). This is a side effect of the get-or-create described in C1. |

---

## 2. Problems

### Critical

**C1. Viewing an org's page creates its submission, and the viewer becomes the "applicant".**
- `apps/accreditation/views.py:34-37` uses `get_or_create(... defaults={'submitted_by': request.user})` on a plain GET, for **any logged-in user**, with no membership check.
- Evidence: submission #10 shows `@sso_admin` as applicant and #12 shows `@psych_mem`. SSO decision notifications go to `submitted_by` (`views.py:197`), so they can reach the wrong person, including the SSO itself.

**C2. Accreditation files are publicly downloadable, and any user can see another org's accreditation.**
- Files are served from `/media/` with no authentication (`orgflow_config/urls.py` uses `static()`). An anonymous GET returns 200.
- `org_accreditation_view` has no access check, so `wildcat_applicant` sees HASBO's remarks and file links.
- Constitutions and financial plans are often confidential.

**C3. Status transitions are not enforced.**
- Submit (`views.py:136`) runs for any status, so Approved and Rejected orgs can resubmit. I reproduced Approved → Submitted.
- Review (`views.py:181-192`) accepts approve, revision or reject on Draft and on already-decided submissions.
- Unknown `action` values still overwrite remarks, set `reviewed_by` and send a notification (reproduced on #8).
- Attaching documents (`views.py:92`) is blocked only for Submitted and Approved. It is allowed while Under Review or Rejected.

**C4. There is no audit trail or history.**
- `remarks` is a single field that each decision overwrites (`views.py:192`), and the textarea is prefilled with the old remarks.
- There are no timestamps on the submission: no `submitted_at`, `reviewed_at` or `created_at` (`models.py:23-41`).
- The "history across years" question cannot be answered. Was this org approved last year? When? By whom? After how many revision rounds?

### High

**H1. The SSO is not notified when an org submits.** `submit_accreditation_view` creates no Notification and sends no email. The SSO has to keep polling the Desk.

**H2. Notifications to orgs are thin.**
- They go only to `submitted_by`, not to all officers or the adviser (`iiee_off` and `jpmap_off` received nothing).
- They do not include the remarks and are not links (`templates/notifications/list.html:66-72`). There is no email.

**H3. Orgs that have not started are invisible.** The Desk lists `AccreditationSubmission` rows only (`views.py:152`). An org that never opened the page does not appear, so the SSO cannot see who is missing in order to chase them or report non-compliance.

**H4. There are no deadlines and no reminders.** The cycle has only `start_date` (`models.py:9`): no submission deadline, revision due date, late flag or automated reminder.

**H5. Requirement and document integrity is weak.**
- Any document can be attached to any requirement. The JPMAP budget file satisfied "Calendar of Projects".
- The same file can satisfy several requirements.
- `SubmittedDocument.document` uses `on_delete=CASCADE` (`models.py:46`). If an officer deletes the repository file after submission, the requirement row disappears silently. A Submitted or Approved package can then lack a mandatory item, and nobody is told.
- `SubmittedDocument` points at a mutable repository `Document`. There is no snapshot or version of what was actually reviewed.

**H6. Deletions cascade silently.**
- Deleting a requirement from the active cycle (`views.py:271`) removes attached rows from all submissions, including Approved ones.
- Deleting an agenda (`apps/kpi/views.py:151`) deletes **every org's KPI targets** under it.
- There is no edit or archive alternative.

**H7. SSO role modeling: `is_staff` is the wrong lever.**
- `is_staff` also grants Django-admin login (an empty admin, `desktop__admin_.png`).
- It does not separate SSO head, coordinator and viewer.
- The SSO gets no read access to org finance (`apps/finance/views.py:15-21`) or private documents.
- Use a dedicated `SSOStaff` group with permissions such as `accreditation.review_submission` and `finance.view_all`.
- Do not tie the role to admin access.

**H8. "Approved" and org status are conflated.**
- Approve sets `Organization.status='Active'` (`views.py:182`). Reject and revision do not change it.
- New orgs created by any student are `Active` immediately (`apps/organizations/views.py:99`) with no SSO vetting.
- "Active" in the directory therefore does not mean "accredited for this AY".
- When a new cycle is activated, last year's approved orgs do not become "pending re-accreditation".

### Medium

- **M1. The review page omits status, dates and the documents' file name, type and size, and has no inline preview.** The `download` attribute forces a download (`templates/accreditation/sso_review.html:34`). There are no per-requirement verdicts or comments; feedback is one free-text box.
- **M2. Revision requests do not require remarks.** An empty remark is accepted, so the org gets "Requires Revision" with no explanation.
- **M3. The "Under Review" status is never set by any code** (only the seed data uses it). There is no "claim / start review" action, so two SSO staff could review the same file.
- **M4. The Desk has no search, no cycle selector, no sorting, no counts and no CSV/PDF export.** All cycles are mixed together (`views.py:152-161`).
- **M5. The Desk's message template maps the `error` tag to a green success alert** (`templates/accreditation/sso_dashboard.html:44` has no `error` branch).
- **M6. KPI data is self-reported with no SSO verification.** `kpi/dashboard.html:74` claims that "KPI progress directly contributes to your annual Student Success Office accreditation score". No such score exists. This is misleading.
- **M7. Only one active cycle is supported.** Activating a cycle silently deactivates the others (`views.py:232,245`). Orgs then see a fresh empty Draft, and their prior-cycle submission is not visible anywhere on the org side.
- **M8. The "Rejected" state is a dead end.** The org UI hides Submit and Replace (`org_status.html` uses the `status in 'Draft Requires Revision'` substring check), and the SSO cannot reopen the submission.

### Low

- L1. The SSO home page is the student landing page with "Register Organization" (`desktop__.png`).
- L2. On the mobile Desk, the Review button and Status are hidden behind horizontal scroll.
- L3. `notifications:mark_read` and `mark_all_read` change state on a GET.
- L4. The requirement delete confirmation is the only safeguard. The cycle-creation modal has "Set active" checked by default, so one click can close the live cycle for all orgs.
- L5. Accreditation pages use per-template `<style>` and message blocks, which duplicates the alert logic with inconsistent tag mapping.

---

## 3. Redundant or confusing features

- **Duplicate notifications.** Seeded and live notifications use two formats ("SSO Update for IIEE: Status is…" and "SSO Update for Institute of…: Your accreditation status is now…").
- **Two status concepts.** `Organization.status` (Active/Pending/Inactive) and `AccreditationSubmission.status` overlap. Neither says "accredited for AY 2026-2027".
- **Document categories are not linked to requirements.** The repository has CBL, Financial and other categories, but requirements are free-text titles. Officers have to match them by hand, and the SSO cannot enforce the match.
- **"SSO Accreditation" and "Budget & Ledger" buttons.** They appear on every org profile for the SSO, but the ledger then rejects the SSO.
- **The KPI page claims a link to accreditation that does not exist.**
- **Students can still register organizations from the SSO's own home page.**

---

## 4. Recommended features for the SSO

**Accreditation lifecycle**
1. Explicit state machine:
   - States: Not Started → Draft → Submitted → Under Review → (Requires Revision → Resubmitted) → Approved, Conditionally Approved or Denied.
   - Allowed transitions are enforced on the server, with a reopen action for SSO only.
2. A `SubmissionEvent` audit log: actor, from/to status, remarks, timestamp and a document snapshot. Show it as a timeline to both the SSO and the org.
3. Per-requirement review: accept or return each item with its own comment. "Request revision" then auto-lists the returned items.
4. Cycle setup:
   - Submission deadline, revision window and end date.
   - Requirement description, downloadable template, required document category and accepted file types.
   - An option to clone requirements from the previous cycle.
   - Edit and archive instead of delete.
5. Snapshot the file at submission time, either as an immutable copy or as a version number, so the reviewed file cannot change underneath.
6. Treat "accredited for AY X" as its own field, with a certificate or recognition number. New orgs start as Pending until the SSO vets them.

**Review efficiency for dozens of orgs**
7. An SSO home dashboard:
   - Counts by status for the active cycle.
   - Not-started orgs.
   - Overdue items.
   - Average turnaround.
   - "My queue" for claimed reviews.
8. Desk controls: search, cycle and category filters, sort by submitted date, pagination, bulk actions ("remind all not-started", "approve selected" with confirmation), and CSV/XLSX export.
9. Inline PDF/image preview with a side-by-side checklist on the review page. On mobile, use a card list instead of the wide table.
10. Reminders: automatic email and in-app notices at T-7, T-3 and T-1 before the deadline, and for revisions left untouched for N days.

**Communication**
11. Notify every officer and the adviser. Include the remarks, link to the page, and send email. Notify the SSO on every submission and resubmission.
12. A comment thread per submission, between the org and the SSO, so communication does not run through personal Messenger.
13. SSO announcements or memos to all orgs or a filtered subset, for example "all Academic orgs".

**Monitoring**
14. Activity and event proposal approval. It does not exist today; projects go straight from Draft to Ongoing.
    - Add an "Activity Proposal" with date, venue, budget, risk and adviser endorsement.
    - The SSO approves or returns it before the activity runs.
    - Post-activity: a required report with attendance and liquidation.
15. Finance oversight: SSO read-only access to all ledgers, a required semestral financial report, and flags for negative balances or missing liquidation.
16. KPI verification:
    - The SSO sets targets per agenda.
    - Orgs report with evidence attachments.
    - The SSO verifies or rejects the numbers.
    - A cross-org KPI rollup per agenda pillar.

**Reporting to administration**
17. Exportable reports:
    - Accredited orgs per AY, with adviser and president.
    - Compliance matrix (orgs × requirements).
    - Revision rounds and turnaround.
    - Activities held per org.
    - KPI attainment per agenda.
    - Year-over-year comparison.

**Role model**
18. `SSO` group permissions: Head can approve, Coordinator can review and recommend, Viewer is read-only. These should be independent of `is_staff`. Add an Adviser endorsement step before a submission reaches the SSO.

---

## 5. Top 5 priorities

1. **Fix data integrity and access (C1, C2):**
   - Stop get-or-create on GET; create a submission only when an officer starts or attaches.
   - Restrict accreditation pages to the org's officers and the SSO.
   - Serve documents through an authorized view instead of public `/media/`.
2. **Enforce the status workflow and keep history (C3, C4, M2, M3):**
   - Server-side transitions and action validation.
   - Remarks required for revision and rejection.
   - Timestamps plus a `SubmissionEvent` audit timeline, and per-cycle history for each org.
3. **Close the notification loop (H1, H2):**
   - Notify the SSO when an org submits.
   - Notify all officers and the adviser of decisions, with remarks and a link.
   - Email delivery, plus deadline and reminder notices with cycle deadlines (H4).
4. **Turn the SSO Desk into a real work queue (H3, M4, L2, L1):**
   - Show every org, including Not Started.
   - Counts, search, cycle filter, dates, export and bulk remind.
   - A mobile card layout.
   - An SSO home dashboard in place of the student landing page.
5. **Make requirements and documents trustworthy, and model the SSO role properly (H5, H6, H7):**
   - Category-matched requirements with templates.
   - Immutable file snapshots at submission, and inline preview.
   - No silent cascade deletes; archive instead.
   - A dedicated SSO permission group with read access to finance and private documents in place of `is_staff`.
   - Then add activity-proposal approval and KPI verification.
