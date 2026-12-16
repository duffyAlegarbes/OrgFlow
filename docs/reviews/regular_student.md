# OrgFlow — Regular Student Review (2nd-year, phone-first)

Tester persona: 2nd-year CIT-U student, mostly on an iPhone 13 (Playwright/Edge emulation), also on desktop at 1440px. Member of one org and curious about others.
Accounts used: a new self-registered account `newstud77269` (pw `Kuyog#2026cit`), `icpep_mem`, `pice_mem`, `wildcat_applicant`.
Screenshots are in `C:/Users/duff/AppData/Local/Temp/claude/s/581237602983/scratchpad/pw/student_shots/`. Scripts are in the `pw/` folder (`reg.js`, `audit.js`, `prof.js`, `dark.js`, `join.js`, `nav.js`, `leak.js`, `misc.js`).

Data I created: account `newstud77269` (profile name "Maria Clara Santos", avatar uploaded, dark mode ON), pending join requests to PsychSoc and to PICE (the PICE one came from a plain GET to `/join/`).

---

## 1) Experience walkthrough (mobile first)

**Speed is great.** Every page loaded in about 85–270 ms server-side. The slowest pages were the finance ledger (670 ms), accreditation (427 ms) and `/kpi/sso/agendas/` (428 ms). I found no horizontal page overflow on any page at 390px.

1. **/login/ (logged out, mobile).** The page looks polished and on-brand, with maroon and gold colours. But on a phone the marketing hero (badge, headline, Docs/KPIs tiles, "SSO accreditation ready" pill) fills the whole first screen. The username field only starts about 1.1 screens down (`mobile__login_.png`).
   - There is no "Forgot password?" link and no show-password toggle.
   - The two "Docs / KPIs" tiles look like buttons but don't do anything.
   - A wrong password gives a clear "Invalid credentials" message, but the username I typed is wiped.
   - Logging in from a deep link always lands on `/`: `?next=/notifications/` is ignored (`apps/login/views.py:15`).
2. **/register/.** The form only asks for username, password and confirm. There is no name, email, student ID or course, so anyone can sign up with no check that they're a CIT-U student. Validation results (`reg.js`):
   - Weak, numeric, common and similar-to-username passwords are all rejected by Django's validators.
   - **But** every password-strength error is labelled "Password confirmation: …" because Django attaches them to `password2`. It reads as if I mistyped the confirmation.
   - Mismatched passwords, duplicate username (`icpep_mem`) and `juan dela cruz<script>` are rejected with sensible messages, and HTML is escaped.
   - **After any error the form is fully cleared, including the username.** The template never re-renders values (`templates/register/register.html:79-84`).
   - Errors appear only in one red box at the top, not next to the field.
   - Success redirects to login with a green "Account created" banner. There is no auto-login.
3. **First run on `/` (zero orgs).** There is a good empty state: "Welcome to OrgFlow, newstud77269! You are not a member of any student organization yet…" with **Explore Organizations** and **Register Organization** buttons, followed by four feature tiles that look tappable but aren't (`new__.png`). "Register Organization" gets almost equal visual weight to "Explore". For a regular student that's the wrong nudge, especially since anyone can create an org that is instantly "Active" with them as President (see Problems).
4. **/organizations/ directory.** There is search plus a category dropdown plus a Filter button (no live filtering). Search works: "comp" returns 3, "ICpEP" 1, "zzz" shows "No Organizations Found".
   - **On mobile every org name is truncated with an ellipsis**, e.g. "Institute of Computer …", "Junior People Manag…", "Philippine Institute of …" (`new__organizations_.png`). You mostly identify orgs by the acronym line.
   - The search placeholder is also cut off.
   - On desktop the directory is nice, with a green "Joined" chip on your orgs (`desk_organizations_.png`). Pending requests get no chip.
5. **Org detail + Join.** The detail page is clear: members list, quick details, "Join Organization" button. After tapping Join there is a green flash "Membership request submitted… Awaiting officer approval." and a "Membership Pending" badge (`join_after.png`).
   - **There is no way to cancel a pending request.** The Leave button only appears for Active members.
   - **Home still says "You are not a member of any student organization yet"**, with no "pending" section.
   - I got **no notification** that the request was received.
6. **/posts/ (Campus Feed).** Good content: post-type chips, "Looking to Partner With" boxes, "Contact <org>" buttons. Search works (e.g. "Hack" or "blood" return 2 cards).
   - The page is very long on mobile (16,000+ px tall with about 10 posts) and has no pagination or "load more".
   - It's read-only for students: no reactions, comments or save, and posts can't be opened on their own page or shared.
7. **/notifications/.** There is a nice empty state ("All Caught Up!"). `pice_mem` had one: "You have pending deliverables in National Civil Engineering Bridge-Building Cup (PICE)". **But the notification isn't a link.** You can only "Mark Read"; you can't jump to the project.
8. **/profile/.**
   - **The literal text `alert-success` is printed at the top of the page** (`new__profile_.png`, `templates/profile/profile.html:28`, a stray template expression outside any tag).
   - **A brand-new student with zero orgs is labelled "Student Officer"** (hard-coded at `profile.html:76`). The bio field is labelled "Officer Position & Responsibilities" and the email placeholder is "officer@university.edu.ph". The whole page assumes you are an officer.
   - Uploading a photo means tapping the avatar. The only hint is a hover overlay, which you can't see on a phone, plus a small line of text lower down.
   - **I uploaded a text file renamed `fake.png` and got "Profile photo updated successfully!"** The validator only checks the extension (`orgflow_config/validators.py:18`), so the result is a broken avatar. I already saw a real broken avatar for `icpep_pres` on the ICpEP member list.
   - The Edit Details modal works, and the browser's email field rejects `notanemail`.
9. **/settings/.**
   - The toggles work, and dark mode previews instantly.
   - **The Save Changes button is at the top of the page.** After scrolling down to the dark-mode toggle it is about 300px above the visible screen, so you have to scroll back up.
   - **The "Email Event Announcements" toggle does nothing.** There is no `send_mail` anywhere in the code.
   - The switch inputs have no associated `<label>`.
10. **Dark mode across pages.** It applies globally through `body.cit-dark-mode` (base.html:54+), and most cards and the navbar are themed. But several things break (contrast measured with `dark.js`):
    - **Posts: "Looking to Partner With" boxes stay light-coloured with light text, contrast 1.05:1, effectively invisible** (`dark_posts_.png`).
    - Org names in posts, acronyms like "(ICpEP)", "View »", "View All", "Contact X" and the footer tagline are maroon on near-black, around 1.7–1.9:1.
    - The "Membership Pending" badge is gold text on a gold background (`join_after.png`).
    - The hamburger icon is maroon on dark.
    - "Student Officer" pill is 1.57:1; "Change Password" is 1.53:1.
11. **Logout** is a POST button in the nav (good, since it's CSRF-safe) and it works.
12. **404 page** (`/does-not-exist/`) is Django's yellow DEBUG page, listing every URL pattern including `admin/` (`mobile__does_not_exist_.png`). It is not responsive, and the custom `templates/404.html` is never used because DEBUG defaults to True (`settings.py:27`). URLs a student might guess, like `/projects/`, `/documents/`, `/finance/` and `/kpi/`, all go to this debug 404 because those apps only have org-scoped routes.

### As a plain member (`icpep_mem`, `pice_mem`)
- **Dashboard is genuinely useful** (`icm__.png`): org hero, roster count, "Your Role: Member", "Orgs joined", quick access to Projects, Documents, KPI, Budget (shows balance ₱23300.00) and a "My Clubs" list. Two quirks: a plain member's role card says "Official Seat", and the dashboard focuses on only one org at a time.
- **Projects:** a filter pill bar and project cards with budget and dates. The project detail shows activities, who each is assigned to, and allocated/spent/remaining budget. Read-only for members, which is fine. There is no "My tasks" view that lists what is assigned to *me* across projects; that is what I'd actually open the app for.
- **Documents:** a list with a download button. On mobile the table is cut off: the category chip is clipped ("Constitution & By-La…") and the action/download column is off-screen inside a scroll container.
- **Finance:** members can see the full ledger (totals, transactions), which is good for transparency. **But on mobile the Amount column is completely off-screen**, so you see dates, descriptions and categories with no amounts (`icm__finance_….png`). Amounts have no thousands separators (₱35000.00).
- **KPI / Accreditation:** visible and read-only. This is fine but not very relevant to a regular member.

### What a non-member can see (`newstud77269`, not an ICpEP member)
- Projects list, project budgets, KPI dashboard, accreditation workspace and the *public* documents are all open to any logged-in user. Finance and manage-members correctly redirect.
- **Leak:** the accreditation workspace (`/accreditation/org/<icpep>/`) links **"ICpEP Annual Budget & Financial Plan"**, a document hidden from non-members on the Documents page (`apps/documents/views.py:26-27` filters `is_public`). The link downloads it with HTTP 200, and **so does the raw `/media/org_documents/icpep_financial_plan.txt` URL when completely logged out** (`leak.js`).

### `wildcat_applicant`
This account has been changed by other reviewers in the shared DB. It is now President of "ZZ Audit Test Society 9420" and "TECHQA Unvetted Org", both **Active** (`wild__.png`). That shows **any freshly registered student can create an org and is instantly its Active President with an Active org status**: `apps/organizations/views.py:99,103-107` sets status Active with no SSO vetting step. Those test orgs then show up in the public directory and feed (e.g. an "SSG / Supreme Student Government 98356" post).

---

## 2) Problems

| # | Severity | Problem | Evidence |
|---|---|---|---|
| 1 | **Critical** | Private org documents are readable by non-members (through the accreditation page) and by logged-out users (through direct `/media/` URLs). | `leak.js` output; `apps/accreditation/views.py` doesn't apply the `is_public` filter; media served without auth |
| 2 | **Critical** (deploy) | DEBUG=True by default. 404s show the Django debug page with the full URL list, including `admin/`. | `/does-not-exist/`, `orgflow_config/settings.py:27` |
| 3 | **High** | Any new account can create an org that is instantly Active with themselves as President, so the directory and feed fill up with junk or impersonating orgs ("Supreme Student Government"). | `organizations/views.py:99-107`, `wild__.png` |
| 4 | **High** | Registration collects no name, email or student ID, so there's no proof you're a CIT-U student and no way to recover an account. There is no "forgot password". | `apps/register/views.py` (bare `UserCreationForm`) |
| 5 | **High** | Mobile tables cut off key data: the Finance amount column, the Documents download/category columns and the Accreditation action column are all hidden. | `icm__finance_*.png`, `nonmem__documents_*.png`, `nonmem__accreditation_*.png` |
| 6 | **High** | Dark mode has unreadable parts: Posts "Looking to Partner With" boxes at 1.05:1, the gold-on-gold Pending badge, and maroon links and acronyms at about 1.7:1. | `dark_posts_.png`, `join_after.png`, `dark.js` |
| 7 | **High** | Profile page bugs: literal "alert-success" text; every user labelled "Student Officer"; upload errors would get the class `alert-error` (not a Bootstrap class) with a success check icon. | `profile.html:28,31,76` |
| 8 | Medium | Image upload only checks the extension, so a renamed text file is accepted as an avatar and shows as broken. | `validators.py:18`, `prof.js` |
| 9 | Medium | Register and login forms wipe everything after an error, including the username. Strength errors are labelled "Password confirmation". | `reg.js` (`userKept:""`), `register.html:66,79-84` |
| 10 | Medium | Login ignores `?next=`, so deep links (e.g. from a shared notification) always land on Home. | `misc.js`, `login/views.py:15` |
| 11 | Medium | Pending join request: no cancel option, no pending state on Home or in the directory, no confirmation notification. | `join.js` |
| 12 | Medium | Join (and probably Leave) runs on a GET: visiting `/organizations/<slug>/join/` silently files a request. | `join.js` "GET join status 302", `views.py:119` |
| 13 | Medium | Notifications aren't links to the project or post they mention, and Mark Read is a GET link. | `templates/notifications/*.html:72` |
| 14 | Medium | The "Email Event Announcements" setting has no effect (the code never sends email). | grep for `send_mail` finds nothing |
| 15 | Medium | Org names are truncated on mobile directory cards. | `new__organizations_.png` |
| 16 | Low | Settings Save button is far from the toggles (off-screen on mobile). | `prof.js` (top = -304px) |
| 17 | Low | The login hero pushes the form below the fold on mobile; the Docs/KPIs tiles look clickable but aren't. | `mobile__login_.png` |
| 18 | Low | Long unpaginated feed (16k px on mobile). | `new__posts_.png` |
| 19 | Low | Missing favicon (404 on every page). | `/favicon.ico` 404 |
| 20 | Low | Peso amounts have no thousands separators; a plain member is shown as "Official Seat". | dashboard and finance screenshots |

## 3) Accessibility findings
- **Tap targets:** most buttons are 34–40px tall, below the 44px guideline. Nav links in the mobile menu are 34px. The bell is 36x36. The project filter pills and "View »" buttons are about 37px. The settings switches are 32x16px, and since their labels aren't associated, tapping the text doesn't toggle them. Footer links are 20px tall.
- **Input font size:** login and register inputs use 0.9–0.92rem (about 14.4px), so **iOS Safari zooms in when you tap a field**.
- **Labels:** unlabeled inputs include directory `search`/`category`, posts `search`/`type`/`org`, documents `search`/`category`, finance `type`/`category` (placeholder only), the settings switches `email_notifications`/`task_reminders`/`dark_mode`, and the profile file input.
- **Alt text:** org logos in the feed have no `alt` (`templates/posts/feed.html:96`, 9 images per page). Profile and org logos elsewhere do have alt text.
- **Keyboard and focus:** Tab order on login is logo → Login → Register → username → password → LOG IN. The nav links and the LOG IN button get `outline: none` with no replacement, so there's **no visible focus indicator** (inputs do get a gold glow). There is no skip link. The **avatar upload trigger is a `div` with tabindex -1**, so keyboard and screen-reader users cannot change their photo.
- **Small text:** "STUDENT ORG PORTAL" is 9.3px, category chips 10.9px, tile captions 10.4px.
- **Contrast:** light mode is mostly fine. In dark mode several elements fall below 3:1 (see Problem 6).
- **Mobile nav:** the hamburger has `aria-label="Toggle navigation"` and the menu is clear (Dashboard, Campus Feed, Organizations, Profile, Settings, bell, Logout). The bell shows only a number ("1"), so check it has an accessible name. The user name pill visible on desktop is missing on mobile.
- **No horizontal page scroll** on any page tested. Tables scroll inside their own container, but there's no visual hint that they do.
- `lang="en"` is set. Most pages have no `<h1>`; headings start at h2/h3.

## 4) Redundant / confusing features
- **The footer repeats the nav** (Dashboard / Directory / Feed / Notifications) on every page and adds about 600px of scrolling on mobile.
- **Officer language everywhere for regular students:** "Student Officer" badge, "Official Seat", "Officer Position & Responsibilities", the "Register Organization" CTA on first run, and marketing copy like "Be a Student Leader Today!".
- **Two ways to reach org tools** (the dashboard Quick Access cards and the org-detail pill buttons) with different labels ("KPI & Student Agenda" vs "KPIs & Agenda"; "Budget & Ledger" shown to non-members, where it just redirects).
- **The org-detail tool pills (Projects, Docs, KPIs, SSO Accreditation, Budget)** are shown to non-members and pending applicants. Some open, some silently bounce back. That is confusing, and it caused the document leak.
- **Decorative feature tiles** on login and home (Docs, KPIs, Centralized Roster…) look like buttons but do nothing.
- **"Dashboard" vs "Home"** both point to `/`, and the dashboard shows only one org at a time ("Switch Org" dropdown).
- **Email toggles** that don't send email.

## 5) Features I'd want (to actually use this)
1. A **"My tasks"** page or home section: everything assigned to me across orgs, with due dates and a "mark done" button.
2. An **events calendar / "What's happening this week"** across orgs I follow, with an add-to-Google-Calendar option.
3. **Follow an org without joining**, and a feed filter "Orgs I follow / my orgs".
4. **Tappable notifications** that link straight to the item, plus a push or email channel (Messenger or email reminders are what students actually read).
5. **Pending-request status** on Home and the directory, with a cancel option.
6. **Profile basics:** real name, course and year, student ID, a CIT-U email with verification, and password reset.
7. A **membership card or QR** for event attendance check-in.
8. **Interaction on posts:** "Interested / Going", comments or questions, and a shareable link for each post.
9. **Org detail info a curious student needs:** meeting schedule, membership fee, how to join, socials and contact person.
10. **Installable app (PWA)** with a bottom tab bar on mobile instead of the hamburger.

## 6) Top 5 priorities
1. **Close the data leaks.** Apply the `is_public` and membership checks in the accreditation view, and serve org documents through an authenticated view instead of the public `/media/` URL. Set DEBUG=False and use the custom 404/500 pages.
2. **Require SSO approval for new orgs.** New orgs should start Pending and stay hidden from the directory and feed until approved. Also make Join/Leave/Mark-read POST-only.
3. **Fix mobile tables.** Turn Finance, Documents and Accreditation rows into stacked cards on phones so amounts and download buttons are visible. Stop truncating org names. Raise input font to 16px and tap targets to 44px.
4. **Fix the student-facing profile and registration.** Remove the stray "alert-success" text and the hard-coded "Student Officer". Keep entered values and show inline field errors on register/login. Add email and forgot-password, honour `?next=`, and validate real image content.
5. **Finish dark mode and accessibility.** Fix the post partner boxes, badges and maroon links in dark mode. Add visible focus styles, labels for search/filter and switches, alt text on feed logos, and a keyboard-reachable avatar upload button. Make notifications link to their target.
