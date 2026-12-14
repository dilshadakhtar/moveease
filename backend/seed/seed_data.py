import asyncio
from sqlmodel import Session, select
from app.core.database import engine, init_db
from app.models.domain import CaseState, MoveCase
from app.teams.move_teams import run_autonomous_pipeline
from app.tools.move_tools import extract_document_fields


async def seed() -> None:
    init_db()
    with Session(engine) as session:
        existing = session.exec(select(MoveCase)).first()
        if existing:
            print("Database already seeded.")
            return

        priya = MoveCase(
            id="case_priya_in",
            tower="Tower A - Cauvery",
            unit_number="A-1204",
            resident_name="Priya Nair",
            resident_role="tenant",
            resident_phone="+91-98450-11223",
            resident_email="priya.nair@example.com",
            preferred_language="en",
            move_type="move_in",
            state=CaseState.DOCS_PENDING,
            target_date="2026-12-19",
            blocking_reason="Missing Bengaluru City Police Tenant Verification Acknowledgement.",
        )

        karthik = MoveCase(
            id="case_karthik_out",
            tower="Tower B - Kabini",
            unit_number="B-0702",
            resident_name="Karthik Shetty",
            resident_role="tenant",
            resident_phone="+91-99001-44556",
            resident_email="karthik.shetty@example.com",
            preferred_language="kn",
            move_type="move_out",
            state=CaseState.VERIFICATION,
            target_date="2026-12-21",
        )

        rohan = MoveCase(
            id="case_rohan_sched",
            tower="Tower C - Tungabhadra",
            unit_number="C-0301",
            resident_name="Rohan Kulkarni",
            resident_role="owner",
            resident_phone="+91-98860-77889",
            resident_email="rohan.k@example.com",
            preferred_language="hi",
            move_type="move_in",
            state=CaseState.DOCS_PENDING,
            target_date="2026-12-22",
        )

        session.add_all([priya, karthik, rohan])
        session.commit()

    for dt in ("rental_agreement", "owner_noc", "govt_id", "aoa_undertaking"):
        extract_document_fields(
            "case_priya_in",
            dt,
            f"Verified {dt} for Priya Nair, Tower A-1204 Bengaluru. Valid Until: 2027-11-30. ID Ref: 4123-5567-8901.",
        )

    for dt in ("owner_noc", "utility_clearance"):
        extract_document_fields(
            "case_karthik_out",
            dt,
            f"Verified {dt} for Karthik Shetty, Tower B-0702 Bengaluru. BESCOM Final Reading 18420 kWh.",
        )
    await run_autonomous_pipeline("case_karthik_out")

    for dt in ("sale_deed", "govt_id", "aoa_undertaking"):
        extract_document_fields(
            "case_rohan_sched",
            dt,
            f"Verified {dt} for Rohan Kulkarni, Tower C-0301 Bengaluru. PAN: ABCDE1234F.",
        )
    await run_autonomous_pipeline("case_rohan_sched", auto_approve_demo=True)
    print("Seeded 3 realistic Bengaluru MoveEase cases successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
