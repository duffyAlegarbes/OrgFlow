import io
import os
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from apps.accreditation.models import (
    AccreditationCycle,
    AccreditationRequirement,
    AccreditationSubmission,
    SubmittedDocument,
)
from apps.documents.models import Document
from apps.events.models import Event
from apps.finance.models import FinancialTransaction
from apps.kpi.models import KPITarget, StudentAgenda
from apps.notifications.models import Notification
from apps.organizations.models import Organization, OrganizationMembership
from apps.posts.models import PartnershipRequest, Post
from apps.projects.models import Project, ProjectActivity

COLLEGE_BY_ACRONYM = {
    "JPSME": "CEA", "PICE": "CEA", "ACIP": "CEA", "IIEE": "CEA", "ICpEP": "CEA",
    "PsychSoc": "CASE", "HASBO": "CNAHS", "JAHTEX": "CMBA", "JPMAP": "CMBA",
}


def generate_org_logo(acronym, bg_hex, accent_hex="#F2C21A"):
    """Generates a crisp 400x400 PNG emblem logo with the organization's acronym."""
    size = (400, 400)
    img = Image.new("RGB", size, bg_hex)
    draw = ImageDraw.Draw(img)

    # Outer & inner crest rings
    draw.ellipse([20, 20, 380, 380], outline=accent_hex, width=14)
    draw.ellipse([42, 42, 358, 358], outline="#FFFFFF", width=4)

    # Load bold font (Windows Arial Bold fallback to Pillow default)
    font_size = 76 if len(acronym) <= 5 else 56
    try:
        font = ImageFont.truetype("arialbd.ttf", font_size)
    except Exception:
        try:
            font = ImageFont.load_default(size=font_size)
        except Exception:
            font = ImageFont.load_default()

    # Center text
    bbox = draw.textbbox((0, 0), acronym, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (size[0] - text_w) / 2
    y = (size[1] - text_h) / 2 - 10
    draw.text((x, y), acronym, fill="#FFFFFF", font=font)

    # Subtitle
    try:
        sub_font = ImageFont.truetype("arialbd.ttf", 22)
    except Exception:
        try:
            sub_font = ImageFont.load_default(size=22)
        except Exception:
            sub_font = ImageFont.load_default()

    sub_text = "CIT-UNIVERSITY"
    sub_bbox = draw.textbbox((0, 0), sub_text, font=sub_font)
    sub_w = sub_bbox[2] - sub_bbox[0]
    draw.text(((size[0] - sub_w) / 2, y + text_h + 24), sub_text, fill=accent_hex, font=sub_font)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return ContentFile(buffer.getvalue(), name=f"{acronym.lower()}_logo.png")


class Command(BaseCommand):
    help = "Seeds all 9 CIT-U student organizations, mock officers, logos, projects, finance, KPIs, accreditation, and posts."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Allow seeding when DEBUG is False or the database is remote (never on production).")
        parser.add_argument("--password", default=os.environ.get("SEED_PASSWORD", ""),
                            help="Password for all demo accounts (or set SEED_PASSWORD).")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Refusing to seed demo data with DEBUG=False. Use --force only on a non-production database.")
        host = connection.settings_dict.get("HOST") or ""
        if host not in ("", "localhost", "127.0.0.1", "::1") and not options["force"]:
            raise CommandError("Refusing to seed demo data into a remote database. Point DATABASE_URL at a local one, or use --force.")
        seed_password = options["password"] or ("OrgFlowPass2026!" if settings.DEBUG else "")
        if not seed_password:
            raise CommandError("Provide --password or SEED_PASSWORD when seeding outside DEBUG.")
        self.stdout.write(self.style.WARNING("Starting OrgFlow demo data seeding..."))

        today = date.today()

        # 1. Seed Institutional Student Agendas (Phase 8)
        agendas_spec = [
            ("Technological Innovation & Applied Engineering", "2026-2027",
             "Advancing technical mastery, research competitions, and industry-ready skills."),
            ("Student Leadership & Community Outreach", "2026-2027",
             "Empowering ethical campus governance, health advocacy, and community service."),
            ("Professional Readiness & Industry Linkage", "2026-2027",
             "Connecting student chapters with national bodies, seminars, and career summits."),
        ]
        agendas = []
        for title, ay, desc in agendas_spec:
            agenda, _ = StudentAgenda.objects.get_or_create(
                title=title, academic_year=ay, defaults={"description": desc}
            )
            agendas.append(agenda)

        # 2. Seed Active Accreditation Cycle & Requirements (Phase 7)
        AccreditationCycle.objects.update(is_active=False)
        cycle, _ = AccreditationCycle.objects.get_or_create(
            academic_year="2026-2027",
            defaults={
                "title": "Annual Student Organization Accreditation",
                "start_date": today - timedelta(days=15),
                "is_active": True,
            },
        )
        if not cycle.is_active:
            cycle.is_active = True
            cycle.save()

        req_cbl, _ = AccreditationRequirement.objects.get_or_create(
            cycle=cycle, title="Constitution & By-Laws (CBL)", defaults={"is_mandatory": True, "document_category": "CBL"}
        )
        req_fin, _ = AccreditationRequirement.objects.get_or_create(
            cycle=cycle, title="Annual Financial Plan & Budget", defaults={"is_mandatory": True, "document_category": "Financial"}
        )
        req_plan, _ = AccreditationRequirement.objects.get_or_create(
            cycle=cycle, title="Calendar of Projects & Activities", defaults={"is_mandatory": False}
        )

        # 3. Define the 9 Organizations & Rich Mock Data
        orgs_data = [
            {
                "acronym": "JPSME",
                "name": "Junior Philippine Society of Mechanical Engineers",
                "category": "Academic",
                "color": "#801D1D",
                "desc": "The official student chapter of Mechanical Engineering students at CIT-U committed to thermodynamic innovation, CAD mastery, and national engineering excellence.",
                "pres": ("jpsme_pres", "Rafael Mendoza", "BSME-4 | JPSME Chapter President"),
                "off": ("jpsme_off", "Camille Navarro", "BSME-3 | VP for Internal Affairs"),
                "mem": ("jpsme_mem", "Marco Villanueva", "BSME-2 | Student Member"),
                "projects": [
                    ("Mechanical Engineering Week & CAD Derby", "Ongoing", Decimal("18500.00"),
                     [("Book Engineering Audio-Visual Hall", "Done"), ("Publish CAD Challenge Guidelines", "Done"), ("Prepare Participant Certificates", "Pending")]),
                    ("Thermodynamics & HVAC Plant Tour", "Planning", Decimal("12000.00"),
                     [("Coordinate Industrial Partner Bus", "Pending"), ("Collect Parent Consent Waivers", "Pending")]),
                ],
                "accred_status": "Approved",
                "post_type": "Event",
                "post_title": "Call for Entries: 2026 SolidWorks CAD Design Derby",
                "post_body": "Calling all Engineering Wildcats! Registration is now open for the annual JPSME CAD Design Derby. Show off your 3D modeling speed and precision.",
            },
            {
                "acronym": "PICE",
                "name": "Philippine Institute of Civil Engineers CIT-U Student Chapter",
                "category": "Academic",
                "color": "#731A1A",
                "desc": "Fostering structural engineering excellence, sustainable infrastructure design, and camaraderie among Civil Engineering students at CIT-University.",
                "pres": ("pice_pres", "Gabriel Santos", "BSCE-4 | PICE Student Chapter President"),
                "off": ("pice_off", "Trisha Bautista", "BSCE-3 | Chapter Treasurer"),
                "mem": ("pice_mem", "Daniel Aquino", "BSCE-2 | General Member"),
                "projects": [
                    ("National Civil Engineering Bridge-Building Cup", "Ongoing", Decimal("22000.00"),
                     [("Procure Balsa Wood & Adhesive Kits", "Done"), ("Invite Structural Engineering Judges", "Pending")]),
                    ("AutoCAD Civil 3D Crash Course", "Completed", Decimal("6500.00"),
                     [("Set Up Computer Lab Access", "Done"), ("Distribute Training Handouts", "Done")]),
                ],
                "accred_status": "Approved",
                "post_type": "Partnership",
                "post_title": "Co-Hosting Request: Campus Infrastructure & Sustainability Fair",
                "post_body": "PICE CIT-U is looking for fellow engineering and architecture chapters to co-host our upcoming green campus design exhibit.",
                "partner_cat": "Academic & Professional",
            },
            {
                "acronym": "ACIP",
                "name": "American Concrete Institute of the Philippines CIT-U Student Chapter",
                "category": "Academic",
                "color": "#5E1212",
                "desc": "Dedicated to advancing concrete materials research, eco-friendly aggregate testing, and international engineering competition readiness.",
                "pres": ("acip_pres", "Miguel Castillo", "BSCE-4 | ACIP Chapter President"),
                "off": ("acip_off", "Alyssa Lim", "BSCE-3 | Research Committee Head"),
                "mem": ("acip_mem", "Kenneth Uy", "BSCE-2 | Lab Volunteer"),
                "projects": [
                    ("Eco-Concrete Mix Compression Lab Series", "Ongoing", Decimal("14000.00"),
                     [("Reserve Material Testing Lab", "Done"), ("Cure 14-Day Sample Cylinders", "Pending")]),
                    ("ACIP Concrete Bowling Ball Competition Prep", "Planning", Decimal("9000.00"),
                     [("Draft Mix Ratio Matrix", "Done"), ("Submit Lab Safety Clearance", "Pending")]),
                ],
                "accred_status": "Submitted",
                "post_type": "Announcement",
                "post_title": "Materials Testing Lab Schedule for ACIP Members",
                "post_body": "Please take note of the updated laboratory hours for curing and compression testing every Wednesday and Friday afternoon.",
            },
            {
                "acronym": "IIEE",
                "name": "Institute of Integrated Electrical Engineers of the Philippines CIT-U",
                "category": "Academic",
                "color": "#8A2222",
                "desc": "Empowering future electrical engineers through power systems workshops, renewable energy advocacy, and licensure review circles.",
                "pres": ("iiee_pres", "Christian Mercado", "BSEE-4 | IIEE Student President"),
                "off": ("iiee_off", "Bea Fernandez", "BSEE-3 | Secretary General"),
                "mem": ("iiee_mem", "Paolo Soriano", "BSEE-2 | General Member"),
                "projects": [
                    ("Solar Microgrid & Renewable Power Seminar", "Planning", Decimal("15000.00"),
                     [("Confirm Industry Speaker from Visayan Electric", "Done"), ("Open Student RSVP Form", "Pending")]),
                    ("Electrical Safety & PLC Wiring Workshop", "Completed", Decimal("8500.00"),
                     [("Acquire Breadboards & Relays", "Done"), ("Conduct Hands-On Assessment", "Done")]),
                ],
                "accred_status": "Under Review",
                "post_type": "Event",
                "post_title": "Free Licensure Exam Peer Review Sessions Every Saturday",
                "post_body": "Join our senior officers for weekly REE review sessions covering Circuit Analysis, Illumination, and Power Systems.",
            },
            {
                "acronym": "PsychSoc",
                "name": "CIT-U Psychology Society",
                "category": "Academic",
                "color": "#6B1B3A",
                "desc": "Promoting mental health awareness, psychological research, and compassionate peer support across the CIT-University campus community.",
                "pres": ("psych_pres", "Hannah Cruz", "BS Psych-4 | PsychSoc President"),
                "off": ("psych_off", "Sophia Reyes", "BS Psych-3 | Advocacy Director"),
                "mem": ("psych_mem", "Justin Ramos", "BS Psych-2 | Peer Facilitator"),
                "projects": [
                    ("Wildcats Mental Health & Wellness Week", "Ongoing", Decimal("16000.00"),
                     [("Set Up Peer Counseling Booths", "Done"), ("Invite Guidance Counselor Keynote", "Done"), ("Distribute Wellness Kits", "Pending")]),
                    ("Psychological Research Colloquium 2026", "Planning", Decimal("7500.00"),
                     [("Call for Undergraduate Abstracts", "Pending")]),
                ],
                "accred_status": "Approved",
                "post_type": "Partnership",
                "post_title": "Looking for Partners: Campus Stress-Relief & Wellness Caravan",
                "post_body": "PsychSoc invites health and student leadership organizations to collaborate on mindfulness booths and wellness talks before finals week.",
                "partner_cat": "Any Student Organization",
            },
            {
                "acronym": "ICpEP",
                "name": "Institute of Computer Engineers of the Philippines CIT-U Student Chapter",
                "category": "Academic",
                "color": "#990000",
                "desc": "Uniting Computer Engineering students through embedded systems hackathons, IoT prototyping, hardware-software integration, and tech leadership.",
                "pres": ("icpep_pres", "Adrian Torres", "BSCpE-4 | ICpEP Chapter President"),
                "off": ("icpep_off", "Chloe Tan", "BSCpE-3 | Technical Affairs Head"),
                "mem": ("icpep_mem", "Ryan Go", "BSCpE-2 | Robotics Member"),
                "projects": [
                    ("CpE Challenge: IoT & Embedded Robotics Hackathon", "Ongoing", Decimal("25000.00"),
                     [("Acquire Arduino & ESP32 Starter Kits", "Done"), ("Configure Local Wi-Fi Mesh for Demo", "Done"), ("Finalize Judging Rubric", "Pending")]),
                    ("Linux & Git Foundations Bootcamp", "Completed", Decimal("5000.00"),
                     [("Publish Workshop GitHub Repo", "Done"), ("Upload Attendance Sheet", "Done")]),
                ],
                "accred_status": "Approved",
                "post_type": "Partnership",
                "post_title": "Seeking Tech Sponsors & Co-Hosts for WildCats Hardware Hack",
                "post_body": "ICpEP CIT-U is opening co-organizer slots for computing and engineering orgs interested in running hardware & AI tracks.",
                "partner_cat": "External Sponsors / Industry",
            },
            {
                "acronym": "HASBO",
                "name": "Health Alliance Student Body Organization",
                "category": "Special Interest",
                "color": "#7F1D1D",
                "desc": "Championing campus public health, blood donation drives, first-aid literacy, and allied health student unity across CIT-U.",
                "pres": ("hasbo_pres", "Bianca Morales", "BSN-4 | HASBO President"),
                "off": ("hasbo_off", "Kevin Dizon", "BSN-3 | Logistics Officer"),
                "mem": ("hasbo_mem", "Erica Pascual", "BSN-2 | Health Volunteer"),
                "projects": [
                    ("Campus Bloodletting & First Aid Drive", "Ongoing", Decimal("13500.00"),
                     [("Coordinate Red Cross Medical Team", "Done"), ("Book Gymnasium Annex", "Done"), ("Prepare Donor Refreshments", "Pending")]),
                    ("Basic Life Support (BLS) Student Training", "Planning", Decimal("9500.00"),
                     [("Confirm Certified Trainers", "Pending")]),
                ],
                "accred_status": "Requires Revision",
                "post_type": "Announcement",
                "post_title": "Save a Life: Campus Blood Donation Drive Next Friday",
                "post_body": "HASBO invites all eligible students and faculty to drop by the Campus Clinic Annex from 8:00 AM to 3:00 PM.",
            },
            {
                "acronym": "JAHTEX",
                "name": "Junior Association of Hospitality and Tourism Executives",
                "category": "Academic",
                "color": "#881337",
                "desc": "Cultivating world-class hospitality, culinary excellence, event management, and tourism leadership among BSHM and BSTM students.",
                "pres": ("jahtex_pres", "Clarisse Gomez", "BSHM-4 | JAHTEX President"),
                "off": ("jahtex_off", "Enzo Padilla", "BSTM-3 | Events Director"),
                "mem": ("jahtex_mem", "Jasmine Ocampo", "BSHM-2 | Culinary Guild Member"),
                "projects": [
                    ("Cebu Heritage & Culinary Tourism Expo", "Ongoing", Decimal("28000.00"),
                     [("Finalize Booth Layout at Main Lobby", "Done"), ("Confirm Local Food Exhibitors", "Done"), ("Schedule Cultural Opening Number", "Pending")]),
                    ("Hotel Operations & Front Office Simulation", "Completed", Decimal("11000.00"),
                     [("Reserve Mock Hotel Suite", "Done"), ("Complete Faculty Evaluation", "Done")]),
                ],
                "accred_status": "Submitted",
                "post_type": "Event",
                "post_title": "Taste the Heritage: Annual Culinary & Tourism Showcase",
                "post_body": "Experience regional delicacies and tourism booths curated by JAHTEX student executives at the CIT-U Activity Center!",
            },
            {
                "acronym": "JPMAP",
                "name": "Junior People Management of the Philippines",
                "category": "Academic",
                "color": "#7C2D12",
                "desc": "Developing future HR leaders, organizational strategists, and workplace innovators among Business Administration students at CIT-University.",
                "pres": ("jpmap_pres", "Patricia Sy", "BSBA-4 | JPMAP Chapter President"),
                "off": ("jpmap_off", "Nathaniel Co", "BSBA-3 | External Relations VP"),
                "mem": ("jpmap_mem", "Andrea Velasco", "BSBA-2 | Student Member"),
                "projects": [
                    ("Campus Career Readiness & Mock Interview Fair", "Ongoing", Decimal("14500.00"),
                     [("Invite HR Recruiters from Cebu IT Park", "Done"), ("Open Resume Clinic Signups", "Pending")]),
                    ("Labor Law & Workplace Ethics Forum", "Draft", Decimal("6000.00"),
                     [("Draft Event Proposal for SSO", "Pending")]),
                ],
                "accred_status": "Draft",
                "post_type": "Partnership",
                "post_title": "Open Invitation: Co-Present the 2026 Career Readiness Summit",
                "post_body": "JPMAP is looking for graduating student societies to join our campus-wide resume clinic and mock interview fair.",
                "partner_cat": "Academic & Professional",
            },
        ]

        # Ensure a universal test applicant exists for Pending join requests
        applicant_user, created = User.objects.get_or_create(
            username="wildcat_applicant",
            defaults={"email": "applicant@cit.edu", "is_active": True},
        )
        if created:
            applicant_user.set_password(seed_password)
            applicant_user.save()
        if hasattr(applicant_user, "profile"):
            applicant_user.profile.full_name = "Lucas Evangelista"
            applicant_user.profile.bio = "BSIT-2 Student eager to join campus organizations."
            applicant_user.profile.save()

        # 4. Iterate and seed each organization thoroughly
        for idx, spec in enumerate(orgs_data):
            acronym = spec["acronym"]
            self.stdout.write(f"  -> Seeding {acronym} ({spec['name']})...")

            # Create President, Officer, Member accounts
            users = {}
            for role_key, (uname, fname, bio) in [("President", spec["pres"]), ("Officer", spec["off"]), ("Member", spec["mem"])]:
                user, u_created = User.objects.get_or_create(
                    username=uname,
                    defaults={"email": f"{uname}@cit.edu", "is_active": True},
                )
                if u_created:
                    user.set_password(seed_password)
                    user.save()
                if hasattr(user, "profile"):
                    user.profile.full_name = fname
                    user.profile.bio = bio
                    user.profile.save()
                users[role_key] = user

            pres_user = users["President"]
            off_user = users["Officer"]
            mem_user = users["Member"]

            # Create Organization + Custom Logo
            college = COLLEGE_BY_ACRONYM.get(acronym, "")
            org, org_created = Organization.objects.get_or_create(
                name=spec["name"],
                defaults={
                    "acronym": acronym,
                    "category": spec["category"],
                    "description": spec["desc"],
                    "contact_email": f"{acronym.lower()}@cit.edu",
                    "status": "Active",
                    "created_by": pres_user,
                },
            )
            if not org.logo:
                logo_file = generate_org_logo(acronym, spec["color"])
                org.logo.save(f"{acronym.lower()}_logo.png", logo_file, save=True)

            # Memberships
            for role_key, u_obj in users.items():
                OrganizationMembership.objects.get_or_create(
                    user=u_obj,
                    organization=org,
                    defaults={"role": role_key, "status": "Active"},
                )

            # Add one Pending join request on the first 4 orgs for realistic officer approvals
            if idx < 4:
                OrganizationMembership.objects.get_or_create(
                    user=applicant_user,
                    organization=org,
                    defaults={"role": "Member", "status": "Pending"},
                )

            # Seed Projects & Sub-Activities
            created_projects = []
            for p_title, p_status, p_budget, act_list in spec["projects"]:
                proj, _ = Project.objects.get_or_create(
                    organization=org,
                    title=p_title,
                    defaults={
                        "description": f"Flagship {acronym} initiative: {p_title}. Organized for CIT-U students with full committee support.",
                        "date_start": today + timedelta(days=7 if p_status == "Planning" else -5),
                        "date_end": today + timedelta(days=14 if p_status != "Completed" else -2),
                        "status": p_status,
                        "budget_allocated": p_budget,
                        "created_by": pres_user,
                    },
                )
                created_projects.append(proj)

                for act_title, act_status in act_list:
                    ProjectActivity.objects.get_or_create(
                        project=proj,
                        title=act_title,
                        defaults={
                            "assigned_to": off_user if act_status == "Done" else mem_user,
                            "status": act_status,
                        },
                    )

            # Seed Financial Transactions (Income & Project-Linked Expenses)
            if not FinancialTransaction.objects.filter(organization=org).exists():
                FinancialTransaction.objects.create(
                    organization=org,
                    transaction_type="Income",
                    category="Dues",
                    title=f"{acronym} Semester Membership Dues Collection",
                    amount=Decimal("20000.00"),
                    transaction_date=today - timedelta(days=20),
                    notes="Verified student membership collection.",
                    recorded_by=off_user,
                )
                FinancialTransaction.objects.create(
                    organization=org,
                    transaction_type="Income",
                    category="Allocation",
                    title="CIT-U Student Council Operational Grant",
                    amount=Decimal("15000.00"),
                    transaction_date=today - timedelta(days=12),
                    notes="Approved institutional funding.",
                    recorded_by=pres_user,
                )
                FinancialTransaction.objects.create(
                    organization=org,
                    project=created_projects[0],
                    transaction_type="Expense",
                    category="Event",
                    title=f"{created_projects[0].title} - Venue & Materials",
                    amount=Decimal("8500.00"),
                    transaction_date=today - timedelta(days=3),
                    notes="Official Receipt #2026-041",
                    recorded_by=off_user,
                )
                FinancialTransaction.objects.create(
                    organization=org,
                    project=created_projects[0],
                    transaction_type="Expense",
                    category="Food",
                    title="Committee & Guest Refreshments",
                    amount=Decimal("3200.00"),
                    transaction_date=today - timedelta(days=1),
                    notes="Official Receipt #2026-058",
                    recorded_by=off_user,
                )

            # Seed Documents (CBL, Financial Report, Proposal)
            doc_cbl, cbl_created = Document.objects.get_or_create(
                organization=org,
                title=f"{acronym} Revised Constitution & By-Laws 2026",
                defaults={
                    "uploaded_by": pres_user,
                    "category": "CBL",
                    "is_public": True,
                },
            )
            if cbl_created or not doc_cbl.file:
                doc_cbl.file.save(
                    f"{acronym.lower()}_cbl_2026.txt",
                    ContentFile(f"{spec['name']} ({acronym})\nOfficial Constitution and By-Laws\nCebu Institute of Technology - University\n".encode()),
                    save=True,
                )

            doc_fin, fin_created = Document.objects.get_or_create(
                organization=org,
                title=f"{acronym} Annual Budget & Financial Plan",
                defaults={
                    "uploaded_by": off_user,
                    "category": "Financial",
                    "is_public": False,
                },
            )
            if fin_created or not doc_fin.file:
                doc_fin.file.save(
                    f"{acronym.lower()}_financial_plan.txt",
                    ContentFile(f"{acronym} Annual Budget Allocation Summary\nPrepared by {off_user.profile.full_name}\n".encode()),
                    save=True,
                )

            # Seed KPI Targets under Student Agendas
            KPITarget.objects.get_or_create(
                organization=org,
                agenda=agendas[0],
                metric_name=f"{acronym} Technical Workshop Attendees",
                defaults={"target_value": Decimal("150.00"), "achieved_value": Decimal("115.00")},
            )
            KPITarget.objects.get_or_create(
                organization=org,
                agenda=agendas[1],
                metric_name="Active Participating Student Members",
                defaults={"target_value": Decimal("100.00"), "achieved_value": Decimal("82.00")},
            )

            # Seed SSO Accreditation Submission & Attached Documents
            sub, _ = AccreditationSubmission.objects.get_or_create(
                organization=org,
                cycle=cycle,
                defaults={
                    "submitted_by": pres_user,
                    "status": spec["accred_status"],
                    "remarks": "All mandatory records verified by Student Success Office." if spec["accred_status"] == "Approved" else (
                        "Please upload updated faculty adviser endorsement." if spec["accred_status"] == "Requires Revision" else ""
                    ),
                },
            )
            SubmittedDocument.objects.get_or_create(
                submission=sub, requirement=req_cbl, defaults={"document": doc_cbl}
            )
            SubmittedDocument.objects.get_or_create(
                submission=sub, requirement=req_fin, defaults={"document": doc_fin}
            )

            # Seed Campus Feed Posts & Partnership Requests
            post, p_created = Post.objects.get_or_create(
                organization=org,
                title=spec["post_title"],
                defaults={
                    "author": pres_user,
                    "content": spec["post_body"],
                    "post_type": spec["post_type"],
                },
            )
            if p_created and spec["post_type"] == "Partnership":
                PartnershipRequest.objects.get_or_create(
                    post=post,
                    defaults={
                        "target_category": spec.get("partner_cat", "Any Student Organization"),
                        "status": "Open",
                    },
                )

            # Campus events: approved and awaiting review, staggered across the month
            event_start = (timezone.localtime() + timedelta(days=3 + 2 * idx)).replace(hour=13, minute=0, second=0, microsecond=0)
            Event.objects.get_or_create(
                organization=org,
                title=f"{acronym} General Assembly",
                defaults={
                    "description": f"Semester general assembly of {spec['name']}.",
                    "venue": "CIT-U Gymnasium" if idx % 2 else "CIT-U Auditorium",
                    "start": event_start,
                    "end": event_start + timedelta(hours=3),
                    "expected_attendees": 80,
                    "status": Event.SUBMITTED if idx % 3 == 2 else Event.APPROVED,
                    "created_by": pres_user,
                },
            )

            if college and not org.college:
                org.college = college
                org.save(update_fields=["college"])

            # Seed Notifications for President & Member
            if not Notification.objects.filter(recipient=pres_user).exists():
                Notification.objects.create(
                    recipient=pres_user,
                    notification_type="Accreditation",
                    message=f"SSO Update for {acronym} (2026-2027): Status is '{spec['accred_status']}'.",
                )
            if not Notification.objects.filter(recipient=mem_user).exists():
                Notification.objects.create(
                    recipient=mem_user,
                    notification_type="Project Task",
                    message=f"You have pending deliverables in {created_projects[0].title} ({acronym}).",
                )

        self.stdout.write(self.style.SUCCESS("\nSuccessfully seeded all 9 CIT-U organizations and every feature!"))
        # SSO staff demo account
        from django.contrib.auth.models import Group

        from apps.organizations.permissions import SSO_GROUP
        sso_user, sso_created = User.objects.get_or_create(username="sso_admin", defaults={"email": "sso@cit.edu"})
        if sso_created:
            sso_user.set_password(seed_password)
            sso_user.save()
        sso_user.groups.add(Group.objects.get_or_create(name=SSO_GROUP)[0])
        self.stdout.write(self.style.SUCCESS("Demo accounts use the password given via --password / SEED_PASSWORD (default in DEBUG: OrgFlowPass2026!). SSO demo user: sso_admin"))
