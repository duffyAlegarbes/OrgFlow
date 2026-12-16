"""
OrgFlow Presentation Generator
Generates an executive 18-slide 16:9 deck with CIT-U branding and speaker notes.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

# ==========================================
# COLOR PALETTE (CIT-U BRAND TOKENS)
# ==========================================
MAROON = RGBColor(128, 29, 29)       # #801D1D
MAROON_DARK = RGBColor(94, 18, 18)   # #5E1212
GOLD = RGBColor(242, 194, 26)        # #F2C21A
GOLD_LIGHT = RGBColor(255, 244, 204) # #FFF4CC
DARK_INK = RGBColor(45, 18, 18)      # #2D1212
MUTED_GRAY = RGBColor(95, 99, 104)   # #5F6368
LIGHT_BG = RGBColor(246, 246, 247)   # #F6F6F7
WHITE = RGBColor(255, 255, 255)
CARD_BG = RGBColor(255, 255, 255)
BORDER_GRAY = RGBColor(229, 231, 235)

prs = Presentation()
# 16:9 Widescreen dimensions
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank_layout = prs.slide_layouts[6]


# ==========================================
# HELPER FUNCTIONS
# ==========================================
def set_slide_background(slide, color):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    bg.line.fill.background()
    return bg


def add_slide_header(slide, badge_text, title_text, subtitle_text):
    # Top Accent Line
    top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), prs.slide_width, Inches(0.12))
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = GOLD
    top_bar.line.fill.background()

    # Header Box
    header_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.7), Inches(1.2))
    tf = header_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0

    # Badge / Category
    p_badge = tf.paragraphs[0]
    p_badge.text = badge_text.upper()
    p_badge.font.size = Pt(10)
    p_badge.font.bold = True
    p_badge.font.color.rgb = MAROON

    # Title
    p_title = tf.add_paragraph()
    p_title.text = title_text
    p_title.font.size = Pt(24)
    p_title.font.bold = True
    p_title.font.color.rgb = DARK_INK
    p_title.space_after = Pt(2)

    # Subtitle
    p_sub = tf.add_paragraph()
    p_sub.text = subtitle_text
    p_sub.font.size = Pt(12)
    p_sub.font.color.rgb = MUTED_GRAY


def add_card(slide, left, top, width, height, bg_color=CARD_BG, border_color=BORDER_GRAY):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    card.fill.solid()
    card.fill.fore_color.rgb = bg_color
    if border_color:
        card.line.color.rgb = border_color
        card.line.width = Pt(1.5)
    else:
        card.line.fill.background()
    return card


def set_speaker_notes(slide, notes_text):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = notes_text


# ==========================================
# SLIDE 1: TITLE SLIDE
# ==========================================
s1 = prs.slides.add_slide(blank_layout)
set_slide_background(s1, LIGHT_BG)

# Golden Hero Banner Box
hero = add_card(s1, Inches(0.8), Inches(0.8), Inches(11.733), Inches(5.9), bg_color=GOLD_LIGHT, border_color=GOLD)

# Hero Content
tb1 = s1.shapes.add_textbox(Inches(1.5), Inches(1.5), Inches(10.3), Inches(4.5))
tf1 = tb1.text_frame
tf1.word_wrap = True

p = tf1.paragraphs[0]
p.text = "BUILT AROUND STUDENT ORGANIZATIONS"
p.font.size = Pt(12)
p.font.bold = True
p.font.color.rgb = MAROON
p.space_after = Pt(12)

p = tf1.add_paragraph()
p.text = "OrgFlow"
p.font.size = Pt(54)
p.font.bold = True
p.font.color.rgb = MAROON

p = tf1.add_paragraph()
p.text = "School Organizational Management System"
p.font.size = Pt(26)
p.font.bold = True
p.font.color.rgb = DARK_INK
p.space_after = Pt(14)

p = tf1.add_paragraph()
p.text = "“Organize the work. Track the impact.”"
p.font.size = Pt(18)
p.font.italic = True
p.font.color.rgb = MAROON

p = tf1.add_paragraph()
p.text = "\nPresenter: Duff Daren Alegarbes  |  CSIT327 Final Project  |  2026"
p.font.size = Pt(13)
p.font.color.rgb = DARK_INK

set_speaker_notes(s1, "Welcome the panel. Introduce OrgFlow as a centralized management platform designed for student organizations, campus officers, and university oversight.")


# ==========================================
# SLIDE 2: THE PROBLEM
# ==========================================
s2 = prs.slides.add_slide(blank_layout)
set_slide_background(s2, LIGHT_BG)
add_slide_header(s2, "Background & Problem Statement", "Fragmented Student Organization Operations", "How student organizations currently struggle with disjointed operational tools.")

problems = [
    ("Scattered Records", "Membership lists, attendance sheets, and project records live across disparate spreadsheets and drives."),
    ("Buried Communication", "Critical event timelines and assigned tasks get lost inside massive, unindexed messaging group chats."),
    ("Financial Blindspots", "Manual receipt logging leads to inconsistent budget allocation, untracked spending, and audit discrepancies."),
    ("Institutional Knowledge Loss", "When senior officers graduate, years of vital documentation, templates, and history vanish.")
]

for idx, (title, desc) in enumerate(problems):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s2, left, top, Inches(5.75), Inches(2.2))
    tb = s2.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s2, "Relate to real campus life—how presidents, treasurers, and advisers waste hours chasing updates across Messenger and Google Sheets.")


# ==========================================
# SLIDE 3: THE SOLUTION
# ==========================================
s3 = prs.slides.add_slide(blank_layout)
set_slide_background(s3, LIGHT_BG)
add_slide_header(s3, "The OrgFlow Solution", "Centralized, Role-Secured Campus Platform", "One web-based workspace connecting students, officers, and university administrators.")

solutions = [
    ("Single Source of Truth", "Consolidates membership directories, project workflows, legal repositories, and ledgers in one web app."),
    ("Multi-Tenant Architecture", "Seamlessly supports students belonging to multiple organizations with distinct leadership roles in each."),
    ("Institutional Bridge", "Connects student leaders directly with the Student Success Office (SSO) for paperless accreditation & KPI audits."),
    ("CIT-U Inspired UI/UX", "Designed around institutional Maroon & Gold visual tokens for intuitive campus-wide adoption.")
]

for idx, (title, desc) in enumerate(solutions):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s3, left, top, Inches(5.75), Inches(2.2), bg_color=GOLD_LIGHT if idx == 0 else CARD_BG, border_color=GOLD if idx == 0 else BORDER_GRAY)
    tb = s3.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s3, "Position OrgFlow not just as a task manager, but as an institutional governance platform solving officer continuity and university compliance.")


# ==========================================
# SLIDE 4: TARGET USERS & ROLE MATRIX
# ==========================================
s4 = prs.slides.add_slide(blank_layout)
set_slide_background(s4, LIGHT_BG)
add_slide_header(s4, "Stakeholder Governance", "Role-Based Access Control Matrix", "Strict backend permission checks tailoring the experience to every user tier.")

roles = [
    ("Student Members & Applicants", "General Membership Tier", [
        "Browse & search organizations directory",
        "Request membership with instant status alerts",
        "View public events, documents, and announcements",
        "Complete assigned project tasks & deliverables"
    ]),
    ("Presidents & Executive Officers", "Operational Leadership Tier", [
        "Review & approve pending membership requests",
        "Delegate activities, set timelines & budgets",
        "Record financial income and project expenses",
        "Attach compliance files & submit SSO accreditation",
        "Publish official campus posts & partnership calls"
    ]),
    ("Student Success Office (SSO)", "Institutional Oversight Tier", [
        "Create & activate academic-year accreditation cycles",
        "Define mandatory compliance requirements",
        "Inspect submitted legal paperwork & audit records",
        "Issue revision notes or approve formal accreditation",
        "Publish university Student Agenda KPI pillars"
    ])
]

for idx, (role_title, tier_sub, bullets) in enumerate(roles):
    left = Inches(0.8 + idx * 3.95)
    top = Inches(1.85)
    add_card(s4, left, top, Inches(3.8), Inches(5.1))
    tb = s4.shapes.add_textbox(left + Inches(0.25), top + Inches(0.25), Inches(3.3), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = role_title
    p1.font.size = Pt(15)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p2 = tf.add_paragraph()
    p2.text = tier_sub
    p2.font.size = Pt(10)
    p2.font.bold = True
    p2.font.color.rgb = MUTED_GRAY
    p2.space_after = Pt(12)
    for b in bullets:
        p_b = tf.add_paragraph()
        p_b.text = f"•  {b}"
        p_b.font.size = Pt(11)
        p_b.font.color.rgb = DARK_INK
        p_b.space_after = Pt(6)

set_speaker_notes(s4, "Explain that permissions are strictly enforced on backend querysets and mutation views—not just hidden buttons.")


# ==========================================
# SLIDE 5: PROJECT OBJECTIVES (SMART)
# ==========================================
s5 = prs.slides.add_slide(blank_layout)
set_slide_background(s5, LIGHT_BG)
add_slide_header(s5, "SMART Project Objectives", "Verified System Milestones", "Concrete functional goals accomplished throughout project development.")

objectives = [
    ("Centralized Platform", "Develop a functional web app unifying activities, members, budgets, and compliance."),
    ("Role-Based Security", "Implement secure session auth with distinct Member, Officer, and SSO Staff tiers."),
    ("Multi-Org Memberships", "Support multi-club memberships without storing single hardcoded roles on profiles."),
    ("Financial Transparency", "Record income, project-linked expenses, and automated remaining fund balances."),
    ("Institutional Compliance", "Digitize academic-year accreditation cycles and student agenda KPI targets."),
    ("Usability Testing", "Deploy responsive, accessible university-themed UI with global dark mode.")
]

for idx, (title, desc) in enumerate(objectives):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 1.7)
    add_card(s5, left, top, Inches(5.75), Inches(1.5))
    tb = s5.shapes.add_textbox(left + Inches(0.3), top + Inches(0.2), Inches(5.15), Inches(1.1))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = f"✓  {title}"
    p1.font.size = Pt(14)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(11)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s5, "Walk the panel through how every SMART objective defined in the project proposal was realized in the final working system.")


# ==========================================
# SLIDE 6: TECHNICAL ARCHITECTURE
# ==========================================
s6 = prs.slides.add_slide(blank_layout)
set_slide_background(s6, LIGHT_BG)
add_slide_header(s6, "System Architecture", "Vertical Slicing & Technology Stack", "Modular package-by-feature design ensuring maintainability and scalability.")

tech_cards = [
    ("Django 4.2+ (Python 3.13)", "Modular Vertical Slicing", [
        "12 Independent Feature Slices:",
        "login, register, home, profile,",
        "user_settings, organizations, documents,",
        "projects, finance, accreditation, kpi, posts, notifications",
        "Feature-owned views, URLs, templates & static files"
    ]),
    ("Supabase PostgreSQL", "Cloud Database Engine", [
        "Hosted relational PostgreSQL database",
        "SSL Session Pooling (Port 5432 / 6543)",
        "Zero-leak credentials via .env & python-dotenv",
        "Connection health checking (conn_health_checks=True)",
        "Automatic schema versioning with Django Migrations"
    ]),
    ("CIT-U Design System", "Responsive User Experience", [
        "Bootstrap 5 Grid + Scoped CSS Tokens",
        "CIT Maroon (#801D1D) & CIT Gold (#F2C21A)",
        "Global persistent Dark Mode theme",
        "Interactive change detection on forms",
        "Accessible, high-contrast academic badges"
    ])
]

for idx, (tech_title, tech_sub, items) in enumerate(tech_cards):
    left = Inches(0.8 + idx * 3.95)
    top = Inches(1.85)
    add_card(s6, left, top, Inches(3.8), Inches(5.1))
    tb = s6.shapes.add_textbox(left + Inches(0.25), top + Inches(0.25), Inches(3.3), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = tech_title
    p1.font.size = Pt(15)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p2 = tf.add_paragraph()
    p2.text = tech_sub
    p2.font.size = Pt(10)
    p2.font.bold = True
    p2.font.color.rgb = MUTED_GRAY
    p2.space_after = Pt(12)
    for it in items:
        p_b = tf.add_paragraph()
        p_b.text = f"•  {it}"
        p_b.font.size = Pt(11)
        p_b.font.color.rgb = DARK_INK
        p_b.space_after = Pt(4)

set_speaker_notes(s6, "Highlight vertical slicing: each feature owns its business capability without monolithic cross-coupling.")


# ==========================================
# SLIDE 7: DATABASE SCHEMA & ERD OVERVIEW
# ==========================================
s7 = prs.slides.add_slide(blank_layout)
set_slide_background(s7, LIGHT_BG)
add_slide_header(s7, "Database Architecture", "Relational Physical ERD (17 Tables)", "Normalized relational schema deployed live to Supabase PostgreSQL.")

erd_clusters = [
    ("Core Identity (3 Tables)", [
        "auth_user (Django default auth engine)",
        "profile_profile (1:1 full name, bio, image)",
        "user_settings_usersettings (1:1 toggles)"
    ]),
    ("Organizations & Teams (2 Tables)", [
        "organizations_organization (Org profile, logo, slug)",
        "organizations_organizationmembership (Bridge M:N with per-org roles & statuses)"
    ]),
    ("Operations & Ledger (4 Tables)", [
        "documents_document (Categorized file archive)",
        "projects_project (Milestones, dates, allocated budget)",
        "projects_projectactivity (Sub-tasks & assignees)",
        "finance_financialtransaction (Income/Expense ledger)"
    ]),
    ("Governance & Social (8 Tables)", [
        "accreditation_accreditationcycle (Academic years)",
        "accreditation_accreditationrequirement (Rules)",
        "accreditation_accreditationsubmission (Reviews)",
        "accreditation_submitteddocument (Bridge)",
        "kpi_studentagenda & kpi_kpitarget (KPIs)",
        "posts_post & posts_partnershiprequest (Feed)",
        "notifications_notification (Real-time alerts)"
    ])
]

for idx, (c_title, c_items) in enumerate(erd_clusters):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s7, left, top, Inches(5.75), Inches(2.2))
    tb = s7.shapes.add_textbox(left + Inches(0.3), top + Inches(0.2), Inches(5.15), Inches(1.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = c_title
    p1.font.size = Pt(15)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    for ci in c_items:
        p2 = tf.add_paragraph()
        p2.text = f"•  {ci}"
        p2.font.size = Pt(11)
        p2.font.color.rgb = DARK_INK
        p2.space_after = Pt(2)

set_speaker_notes(s7, "Explain relational integrity: Many-to-Many membership resolution, academic year cycle scoping, and financial relation linking.")


# ==========================================
# SLIDE 8: CIT.EDU DESIGN SYSTEM & DARK MODE
# ==========================================
s8 = prs.slides.add_slide(blank_layout)
set_slide_background(s8, LIGHT_BG)
add_slide_header(s8, "User Experience & Visual Identity", "CIT-U Inspired Branding & Global Dark Mode", "Consistent institutional look with accessible contrast tokens.")

ux_pillars = [
    ("Color Tokens & Identity", "Built around CIT-U Maroon (#801D1D) and Gold (#F2C21A). High-contrast surfaces replace heavy tan tones with modern ivory & white cards."),
    ("Single-Line Navigation", "Compact navbar with brand crest, icon-labeled links, user identity pill, live notification bell, and session logout."),
    ("Persistent Dark Mode", "Global theme saved to Supabase per user. Instant preview toggle in Settings with dark surface overrides across all 12 feature apps."),
    ("Smart Form Change Detection", "Client-side change listeners lock Save buttons in unsaturated gray until actual form modifications occur, preventing empty submissions.")
]

for idx, (title, desc) in enumerate(ux_pillars):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s8, left, top, Inches(5.75), Inches(2.2))
    tb = s8.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s8, "Show how familiar university styling builds user trust while accessible dark mode supports late-night student work.")


# ==========================================
# SLIDE 9: AUTHENTICATION, PROFILE & SETTINGS
# ==========================================
s9 = prs.slides.add_slide(blank_layout)
set_slide_background(s9, LIGHT_BG)
add_slide_header(s9, "Core User Foundation", "Authentication, Academic Profile & Settings", "Secure onboarding and verified institutional student identification.")

auth_features = [
    ("Protected Authentication", "Django session auth with password complexity enforcement, guest redirection away from auth forms, and session persistence."),
    ("Academic Profile Standards", "Full Name highlighted as primary student identity, while @username remains locked as a permanent institutional account ID."),
    ("Dynamic Avatar Upload", "Hover camera overlay triggers native file picker; auto-submits and persists to media storage with format & size validation."),
    ("Persistent Settings", "User toggles for Email Event Announcements, Task Deadline Reminders, and in-app Password Management modal.")
]

for idx, (title, desc) in enumerate(auth_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s9, left, top, Inches(5.75), Inches(2.2))
    tb = s9.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s9, "Highlight that signals automatically provision Profile and Settings rows upon registration, preventing orphan user records.")


# ==========================================
# SLIDE 10: ORGANIZATIONS & MEMBERSHIP GOVERNANCE
# ==========================================
s10 = prs.slides.add_slide(blank_layout)
set_slide_background(s10, LIGHT_BG)
add_slide_header(s10, "Organization Management", "Campus Directory & Multi-Club Governance", "Discovering clubs, requesting membership, and managing officer rosters.")

org_features = [
    ("9 Seeded CIT-U Organizations", "Pre-loaded with departmental engineering, computing, health, hospitality, and psychology societies with custom crest logos."),
    ("Search & Category Filtering", "Fast search by name, acronym, or mission; category filters (Academic, Special Interest, Leadership, etc.) with 'Joined' badges."),
    ("Join & Approval Workflow", "Students request membership (Pending status) ➔ Officers approve/reject from dedicated control panel with live badge counts."),
    ("Presidential Authority Controls", "Only Presidents can promote/demote roles (President, Officer, Member, Adviser) or remove members. Sole Presidents cannot abandon clubs.")
]

for idx, (title, desc) in enumerate(org_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s10, left, top, Inches(5.75), Inches(2.2))
    tb = s10.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s10, "Explain how multi-tenancy works: a user has independent roles across different organizations via the bridge table.")


# ==========================================
# SLIDE 11: DYNAMIC MULTI-TENANT DASHBOARD
# ==========================================
s11 = prs.slides.add_slide(blank_layout)
set_slide_background(s11, LIGHT_BG)
add_slide_header(s11, "Executive Operations", "Dynamic Multi-Tenant Dashboard", "Real-time institutional workspace adapting to the active organization.")

dash_features = [
    ("Zero-State Onboarding", "New users with 0 active clubs receive an encouraging orientation banner with guided shortcuts to discover or create clubs."),
    ("Instant Organization Switcher", "Multi-club members can switch operational context in one click (?org=slug) from the header dropdown or 'My Clubs' list."),
    ("Live Cloud Metrics", "Total Roster headcount, Your Leadership Role gold card, Pending Applicants counter, and Financial Balance query live from Supabase."),
    ("Role-Adaptive Quick Access", "Presidents and Officers see management actions (Roster, Accreditation); General Members see resource directories.")
]

for idx, (title, desc) in enumerate(dash_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s11, left, top, Inches(5.75), Inches(2.2))
    tb = s11.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s11, "Emphasize zero hardcoded mock data: metrics calculate live from Supabase based on the currently selected organization.")


# ==========================================
# SLIDE 12: CENTRALIZED DOCUMENT REPOSITORY
# ==========================================
s12 = prs.slides.add_slide(blank_layout)
set_slide_background(s12, LIGHT_BG)
add_slide_header(s12, "Institutional Memory", "Centralized Document Repository", "Perpetual digital archive that preserves organization history across graduations.")

doc_features = [
    ("Standardized Classification", "Structured categories: Constitution & By-Laws (CBL), Financial Reports, Project Proposals, Minutes, and Documentation."),
    ("Granular Visibility Control", "Mark documents 'Public' (viewable by all campus students) or 'Internal' (restricted strictly to active club members)."),
    ("Upload Security Validation", "Cross-cutting validator blocks dangerous executables (.exe, .py, .js) and enforces strict file size ceilings (10 MB)."),
    ("Integrated Accreditation Link", "Repository files can be attached directly to annual SSO compliance checklists without re-uploading duplicates.")
]

for idx, (title, desc) in enumerate(doc_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s12, left, top, Inches(5.75), Inches(2.2))
    tb = s12.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s12, "Explain how private financial records stay hidden from non-members at the database query level.")


# ==========================================
# SLIDE 13: PROJECT MANAGEMENT & FINANCIAL LEDGER
# ==========================================
s13 = prs.slides.add_slide(blank_layout)
set_slide_background(s13, LIGHT_BG)
add_slide_header(s13, "Execution & Finance", "Project Workflows & Real-Time Ledger", "Tracking campus initiatives from planning to automated financial balances.")

proj_features = [
    ("Lifecycle Project Tracker", "Manage student initiatives across 5 phases: Draft, In Planning, Ongoing, Completed, and Archived with status filters."),
    ("Task Delegation & Checklists", "Officers delegate sub-activities to specific members with real-time completion percentage progress bars."),
    ("Integrated Financial Ledger", "Record organization Income (dues, university grants) and Expenses optionally linked directly to a specific Project."),
    ("Live Fund Computations", "Automatically calculates Total Income, Total Spent, and Remaining Balance across both the Project and Organization dashboards.")
]

for idx, (title, desc) in enumerate(proj_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s13, left, top, Inches(5.75), Inches(2.2))
    tb = s13.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s13, "Demonstrate how recording a project expense updates both the organization ledger and the project remaining budget automatically.")


# ==========================================
# SLIDE 14: KPI & STUDENT AGENDA MONITORING
# ==========================================
s14 = prs.slides.add_slide(blank_layout)
set_slide_background(s14, LIGHT_BG)
add_slide_header(s14, "Impact Measurement", "KPI & Student Agenda Monitoring", "Aligning student organization outputs with institutional university strategic goals.")

kpi_features = [
    ("Institutional Student Agendas", "Strategic university pillars (Technological Innovation, Leadership & Outreach, Industry Linkage) set for the academic year."),
    ("Quantitative Metric Targets", "Officers define measurable milestone targets (e.g. 150 Workshop Attendees, 100 Beneficiaries) under each agenda."),
    ("Real-Time Output Logging", "Officers log verified post-event counts; the system updates completion progress bars smoothly with zero linter warnings."),
    ("Institutional Alignment Score", "Aggregates overall organization accomplishment percentage to provide quantifiable audit data for end-of-year reviews.")
]

for idx, (title, desc) in enumerate(kpi_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s14, left, top, Inches(5.75), Inches(2.2))
    tb = s14.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s14, "Explain how OrgFlow bridges qualitative club events with quantitative outcomes evaluated by university leadership.")


# ==========================================
# SLIDE 15: SSO ACCREDITATION SYSTEM
# ==========================================
s15 = prs.slides.add_slide(blank_layout)
set_slide_background(s15, LIGHT_BG)
add_slide_header(s15, "Institutional Oversight", "Student Success Office (SSO) Accreditation", "End-to-end digital compliance workflows without touching developer admin panels.")

accred_features = [
    ("Academic-Year Scoped Cycles", "Compliance cycles are tied to academic years (e.g. 2026-2027), preserving historical compliance records permanently."),
    ("Officer Submission Workspace", "Checklist shows mandatory/optional items; officers attach repository documents with validation blocking incomplete submissions."),
    ("Self-Service SSO Portal", "SSO staff create cycles, manage requirements, and publish agendas directly inside the UI without Django Admin."),
    ("Interactive Evaluation Loop", "SSO staff inspect legal documents, enter feedback remarks, and mark submissions Approved, Requires Revision, or Rejected.")
]

for idx, (title, desc) in enumerate(accred_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s15, left, top, Inches(5.75), Inches(2.2))
    tb = s15.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s15, "Highlight how the SSO Desk eliminates email chains and physical compliance binders while safeguarding accreditation integrity.")


# ==========================================
# SLIDE 16: CAMPUS FEED, PARTNERSHIPS & NOTIFICATIONS
# ==========================================
s16 = prs.slides.add_slide(blank_layout)
set_slide_background(s16, LIGHT_BG)
add_slide_header(s16, "Campus Networking", "Campus Feed, Partnerships & Live Alerts", "Unifying organization outreach and automated event-driven notifications.")

social_features = [
    ("Campus-Wide Feed", "Stream of Announcements, Event Updates, and Partnership Requests filterable by organization, type, and keyword search."),
    ("Structured Partnership Requests", "Clubs broadcast co-hosting needs specifying target categories (Sponsors, Academic, etc.) and Open/Closed status."),
    ("Anti-Impersonation Controls", "Strict backend validation prevents users from publishing or editing posts under organizations they do not lead."),
    ("Event-Driven Notifications", "Automated alerts with global navbar bell counter on Membership Approvals, Task Assignments, and SSO Accreditation decisions.")
]

for idx, (title, desc) in enumerate(social_features):
    left = Inches(0.8 + (idx % 2) * 5.95)
    top = Inches(1.85 + (idx // 2) * 2.5)
    add_card(s16, left, top, Inches(5.75), Inches(2.2))
    tb = s16.shapes.add_textbox(left + Inches(0.3), top + Inches(0.3), Inches(5.15), Inches(1.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(16)
    p1.font.bold = True
    p1.font.color.rgb = MAROON
    p1.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = DARK_INK

set_speaker_notes(s16, "Show how OrgFlow turns isolated student clubs into an interconnected, collaborative campus community.")


# ==========================================
# SLIDE 17: SECURITY, HARDENING & SCOPE BOUNDARIES
# ==========================================
s17 = prs.slides.add_slide(blank_layout)
set_slide_background(s17, LIGHT_BG)
add_slide_header(s17, "Production Readiness", "Security Safeguards & Scope Limitations", "Architectural measures ensuring data protection and realistic system boundaries.")

# Left Column: Security Safeguards
add_card(s17, Inches(0.8), Inches(1.85), Inches(5.75), Inches(5.1))
tb_sec = s17.shapes.add_textbox(Inches(1.1), Inches(2.1), Inches(5.15), Inches(4.6))
tf_sec = tb_sec.text_frame
tf_sec.word_wrap = True
p = tf_sec.paragraphs[0]
p.text = "Security & Production Hardening"
p.font.size = Pt(16)
p.font.bold = True
p.font.color.rgb = MAROON
p.space_after = Pt(10)
sec_points = [
    "Environment-Driven Config: Secrets (SECRET_KEY, DB URL, DEBUG) stored securely in .env.",
    "Database Pooler Safety: conn_max_age=0 & conn_health_checks=True prevent Supabase idle drops.",
    "File Upload Validation: Blocks unsafe executables (.exe, .py, .js) and enforces size limits.",
    "Role Ownership Checks: Backend queryset filtering ensures only verified officers can mutate data.",
    "Custom Error Handlers: Branded 404 Not Found, 403 Forbidden, and standalone 500 pages."
]
for sp in sec_points:
    p_b = tf_sec.add_paragraph()
    p_b.text = f"✓  {sp}"
    p_b.font.size = Pt(11)
    p_b.font.color.rgb = DARK_INK
    p_b.space_after = Pt(6)

# Right Column: Scope Boundaries
add_card(s17, Inches(6.75), Inches(1.85), Inches(5.75), Inches(5.1))
tb_lim = s17.shapes.add_textbox(Inches(7.05), Inches(2.1), Inches(5.15), Inches(4.6))
tf_lim = tb_lim.text_frame
tf_lim.word_wrap = True
p = tf_lim.paragraphs[0]
p.text = "Scope Limitations (Current Release)"
p.font.size = Pt(16)
p.font.bold = True
p.font.color.rgb = DARK_INK
p.space_after = Pt(10)
lim_points = [
    "Academic Scope: Tailored for student organizations; not a general enterprise ERP/payroll system.",
    "Financial Boundaries: Internal fund allocation and expense ledger; no direct bank/e-wallet gateway.",
    "Communication: Feed announcements and automated alerts; no real-time video or chat calling.",
    "Form Factor: Fully responsive web application optimized for desktop and mobile browsers."
]
for lp in lim_points:
    p_b = tf_lim.add_paragraph()
    p_b.text = f"•  {lp}"
    p_b.font.size = Pt(11)
    p_b.font.color.rgb = MUTED_GRAY
    p_b.space_after = Pt(8)

set_speaker_notes(s17, "Articulating security measures and scope boundaries demonstrates professional software engineering maturity to the panel.")


# ==========================================
# SLIDE 18: CONCLUSION & Q&A
# ==========================================
s18 = prs.slides.add_slide(blank_layout)
set_slide_background(s18, LIGHT_BG)

hero_end = add_card(s18, Inches(0.8), Inches(0.8), Inches(11.733), Inches(5.9), bg_color=GOLD_LIGHT, border_color=GOLD)
tb18 = s18.shapes.add_textbox(Inches(1.5), Inches(1.8), Inches(10.3), Inches(4.0))
tf18 = tb18.text_frame
tf18.word_wrap = True

p = tf18.paragraphs[0]
p.text = "BUILT AROUND STUDENT EXCELLENCE"
p.font.size = Pt(12)
p.font.bold = True
p.font.color.rgb = MAROON
p.space_after = Pt(8)

p = tf18.add_paragraph()
p.text = "OrgFlow"
p.font.size = Pt(50)
p.font.bold = True
p.font.color.rgb = MAROON

p = tf18.add_paragraph()
p.text = "12 Modular Slices  •  17 Cloud Tables  •  End-to-End Governance"
p.font.size = Pt(18)
p.font.bold = True
p.font.color.rgb = DARK_INK
p.space_after = Pt(18)

p = tf18.add_paragraph()
p.text = "Thank you! Open for Questions & Live Demonstration."
p.font.size = Pt(22)
p.font.bold = True
p.font.color.rgb = MAROON

p = tf18.add_paragraph()
p.text = "\nDuff Daren Alegarbes  |  Cebu Institute of Technology - University"
p.font.size = Pt(13)
p.font.color.rgb = MUTED_GRAY

set_speaker_notes(s18, "Thank the faculty and panel. Offer to demonstrate any specific slice or dive into the Supabase database schema.")

# ==========================================
# SAVE PRESENTATION
# ==========================================
output_filename = "OrgFlow_Presentation.pptx"
prs.save(output_filename)
print(f"Presentation successfully saved to: {output_filename}")