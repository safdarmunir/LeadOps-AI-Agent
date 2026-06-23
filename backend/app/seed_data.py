from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.lead import Lead, LeadStatus

SYNTHETIC_LEADS = [
    (
        "Apex Revenue Partners",
        "Aisha Khan",
        "aisha.khan@apex-revenue.example",
        "Houston, TX",
        "new",
    ),
    (
        "Blue Harbor Medical Billing",
        "Daniel Brooks",
        "daniel.brooks@blueharbor.example",
        "Tampa, FL",
        "qualified",
    ),
    (
        "CedarPoint RCM Services",
        "Maya Patel",
        "maya.patel@cedarpoint.example",
        "Chicago, IL",
        "follow_up",
    ),
    ("ClearPath Claims Group", "Jordan Lee", "jordan.lee@clearpath.example", "Phoenix, AZ", "new"),
    (
        "Crestline Billing Solutions",
        "Sofia Martinez",
        "sofia.martinez@crestline.example",
        "San Antonio, TX",
        "contacted",
    ),
    (
        "Everwell Practice Support",
        "Noah Wilson",
        "noah.wilson@everwell.example",
        "Denver, CO",
        "qualified",
    ),
    (
        "Frontier Revenue Cycle",
        "Olivia Chen",
        "olivia.chen@frontier-rc.example",
        "Seattle, WA",
        "new",
    ),
    (
        "Granite Medical Accounts",
        "Ethan Davis",
        "ethan.davis@granite-accounts.example",
        "Boston, MA",
        "meeting_booked",
    ),
    (
        "Harborview Billing Co.",
        "Priya Shah",
        "priya.shah@harborview.example",
        "Miami, FL",
        "follow_up",
    ),
    (
        "Insight Health Finance",
        "Lucas Brown",
        "lucas.brown@insight-health.example",
        "Nashville, TN",
        "new",
    ),
    (
        "Juniper Claims Management",
        "Emma Garcia",
        "emma.garcia@juniper-claims.example",
        "Austin, TX",
        "qualified",
    ),
    (
        "Keystone Practice Revenue",
        "James Taylor",
        "james.taylor@keystone-revenue.example",
        "Philadelphia, PA",
        "contacted",
    ),
    (
        "Lighthouse RCM Advisors",
        "Hannah Moore",
        "hannah.moore@lighthouse-rcm.example",
        "Portland, OR",
        "new",
    ),
    (
        "Meridian Medical Collections",
        "Omar Ali",
        "omar.ali@meridian-collections.example",
        "Atlanta, GA",
        "lost",
    ),
    (
        "Northstar Billing Partners",
        "Grace Kim",
        "grace.kim@northstar-billing.example",
        "Minneapolis, MN",
        "new",
    ),
    (
        "Oakline Revenue Services",
        "Benjamin Clark",
        "benjamin.clark@oakline.example",
        "Dallas, TX",
        "qualified",
    ),
    (
        "Pinnacle Claims Support",
        "Zara Ahmed",
        "zara.ahmed@pinnacle-claims.example",
        "Newark, NJ",
        "follow_up",
    ),
    (
        "Quartz Healthcare Billing",
        "Henry Walker",
        "henry.walker@quartz-billing.example",
        "Las Vegas, NV",
        "new",
    ),
    (
        "Redwood RCM Network",
        "Amelia Hall",
        "amelia.hall@redwood-rcm.example",
        "Sacramento, CA",
        "contacted",
    ),
    (
        "Summit Practice Finance",
        "Ryan Young",
        "ryan.young@summit-finance.example",
        "Columbus, OH",
        "new",
    ),
    (
        "Trinity Billing Works",
        "Nina Flores",
        "nina.flores@trinity-billing.example",
        "Orlando, FL",
        "new",
    ),
    (
        "Unity RCM Advisors",
        "Caleb Reed",
        "caleb.reed@unity-rcm.example",
        "Raleigh, NC",
        "qualified",
    ),
    (
        "Valley Claims Partners",
        "Lena Ortiz",
        "lena.ortiz@valley-claims.example",
        "San Diego, CA",
        "contacted",
    ),
    (
        "Westbridge Medical Revenue",
        "Marcus Green",
        "marcus.green@westbridge.example",
        "Detroit, MI",
        "follow_up",
    ),
    (
        "Zenith Practice Billing",
        "Farah Iqbal",
        "farah.iqbal@zenith-billing.example",
        "New York, NY",
        "new",
    ),
]


def seed() -> int:
    """Insert idempotent synthetic B2B medical-billing demonstration leads."""
    inserted = 0
    with SessionLocal() as database:
        for company_name, contact_name, email, location, status in SYNTHETIC_LEADS:
            exists = database.scalar(select(Lead.id).where(Lead.email == email))
            if exists:
                continue
            website_slug = company_name.lower().replace(" ", "-").replace(".", "")
            database.add(
                Lead(
                    company_name=company_name,
                    contact_name=contact_name,
                    email=email,
                    phone="+1-555-0100",
                    website=f"https://{website_slug}.example",
                    industry="Medical Billing / RCM",
                    location=location,
                    employee_count=40,
                    annual_revenue_range="$1M-$5M",
                    lead_source="synthetic_demo",
                    status=LeadStatus(status),
                    notes="Synthetic demonstration record. Not a real business contact.",
                )
            )
            inserted += 1
        database.commit()
    return inserted


if __name__ == "__main__":
    print(f"Seeded {seed()} synthetic leads.")
