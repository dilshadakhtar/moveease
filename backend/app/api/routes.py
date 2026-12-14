from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlmodel import Session, select
from app.core.config import load_community_config
from app.core.database import engine
from app.core.events import event_bus
from app.core.security import encrypt_bytes
from app.models.domain import (
    ApprovalRequest,
    AuditLog,
    CaseDocument,
    CaseState,
    FinancialLedger,
    InspectionRecord,
    LiftBooking,
    MoveCase,
    VALID_TRANSITIONS,
)
from app.teams.move_teams import handle_concierge_chat, run_autonomous_pipeline
from app.tools.move_tools import (
    book_slot,
    extract_document_fields,
    get_available_slots,
    get_case_status,
    validate_gate_pass,
    write_audit_log,
)

router = APIRouter(prefix="/api")


class CreateCaseRequest(BaseModel):
    tower: str
    unit_number: str
    resident_name: str
    resident_role: str = "tenant"
    resident_phone: str
    resident_email: str
    preferred_language: str = "en"
    move_type: str = "move_in"
    target_date: str
    dpdp_consent: bool = True


class ChatRequest(BaseModel):
    case_id: Optional[str] = None
    message: str
    language: str = "en"


class ApprovalDecisionRequest(BaseModel):
    decision: str
    decided_by: str = "Estate Manager Ananya Rao"
    note: str = ""


class BookSlotRequest(BaseModel):
    booking_date: str
    slot_id: str


class GateScanRequest(BaseModel):
    qr_token: str
    scan_action: str = "entry"
    guard_name: str = "Guard Ramesh"


class DisputeInspectionRequest(BaseModel):
    dispute_note: str


@router.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "MoveEase Agentic Backend"}


@router.get("/community/{community_id}")
def get_community(community_id: str = "comm_peb_01") -> Dict[str, Any]:
    return load_community_config(community_id)


@router.get("/cases")
def list_cases() -> List[Dict[str, Any]]:
    with Session(engine) as session:
        cases = session.exec(select(MoveCase).order_by(MoveCase.created_at.desc())).all()
        return [c.model_dump(mode="json") for c in cases]


@router.post("/cases")
async def create_case(req: CreateCaseRequest) -> Dict[str, Any]:
    if not req.dpdp_consent:
        raise HTTPException(status_code=400, detail="Explicit DPDP Act 2023 consent is required to initiate onboarding.")
    with Session(engine) as session:
        case = MoveCase(
            tower=req.tower,
            unit_number=req.unit_number,
            resident_name=req.resident_name,
            resident_role=req.resident_role,
            resident_phone=req.resident_phone,
            resident_email=req.resident_email,
            preferred_language=req.preferred_language,
            move_type=req.move_type,
            target_date=req.target_date,
            state=CaseState.DOCS_PENDING,
            dpdp_consent=True,
        )
        session.add(case)
        session.commit()
        session.refresh(case)

    write_audit_log(
        case_id=case.id,
        actor_type="human",
        actor_name=req.resident_name,
        action="create_case_with_dpdp_consent",
        details={"move_type": req.move_type, "unit": f"{req.tower}-{req.unit_number}"},
    )
    return {"case": case.model_dump(mode="json")}


@router.get("/cases/{case_id}")
def fetch_case(case_id: str) -> Dict[str, Any]:
    bundle = get_case_status(case_id)
    if "error" in bundle:
        raise HTTPException(status_code=404, detail=bundle["error"])
    with Session(engine) as session:
        logs = session.exec(
            select(AuditLog).where(AuditLog.case_id == case_id).order_by(AuditLog.timestamp.desc())
        ).all()
        bundle["audit_logs"] = [l.model_dump(mode="json") for l in logs]
    return bundle


@router.post("/cases/{case_id}/documents")
async def upload_document(
    case_id: str,
    doc_type: str = Form(...),
    simulated_ocr_text: str = Form(""),
    file: Optional[UploadFile] = File(None),
) -> Dict[str, Any]:
    filename = file.filename if file else f"{doc_type}_upload.pdf"
    if file:
        raw_bytes = await file.read()
        _encrypted = encrypt_bytes(raw_bytes)
        if not simulated_ocr_text:
            simulated_ocr_text = raw_bytes.decode("utf-8", errors="ignore")

    if not simulated_ocr_text:
        with Session(engine) as session:
            case = session.get(MoveCase, case_id)
            resident = case.resident_name if case else "Resident"
        simulated_ocr_text = (
            f"Document Type: {doc_type}. Executed by {resident} for Prestige Emerald Bay Bengaluru. "
            f"Valid Until: 2027-12-31. Aadhaar: 4512 8890 3412."
        )

    extraction = extract_document_fields(
        case_id=case_id,
        doc_type=doc_type,
        raw_ocr_text=simulated_ocr_text,
        filename=filename,
    )
    pipeline_res = await run_autonomous_pipeline(case_id)
    return {"extraction": extraction, "pipeline": pipeline_res}


@router.post("/cases/{case_id}/run-pipeline")
async def trigger_pipeline(case_id: str, auto_approve_demo: bool = False) -> Dict[str, Any]:
    return await run_autonomous_pipeline(case_id, auto_approve_demo=auto_approve_demo)


@router.get("/slots")
def fetch_slots(tower: str, target_date: str, community_id: str = "comm_peb_01") -> Dict[str, Any]:
    return get_available_slots(community_id=community_id, tower=tower, target_date=target_date)


@router.post("/cases/{case_id}/book-slot")
async def reserve_slot(case_id: str, req: BookSlotRequest) -> Dict[str, Any]:
    res = book_slot(case_id=case_id, booking_date=req.booking_date, slot_id=req.slot_id)
    if "error" in res:
        raise HTTPException(status_code=400, detail=res)
    return res


@router.get("/admin/dashboard")
def admin_dashboard() -> Dict[str, Any]:
    with Session(engine) as session:
        cases = session.exec(select(MoveCase)).all()
        approvals = session.exec(select(ApprovalRequest).where(ApprovalRequest.status == "pending")).all()
        bookings = session.exec(select(LiftBooking).where(LiftBooking.status == "confirmed")).all()

    return {
        "kpis": {
            "total_active_cases": len([c for c in cases if c.state != CaseState.COMPLETED]),
            "moves_scheduled": len([c for c in cases if c.state in (CaseState.SCHEDULED, CaseState.IN_PROGRESS)]),
            "pending_approvals": len(approvals),
            "blocked_or_escalated": len([c for c in cases if c.state in (CaseState.BLOCKED, CaseState.ESCALATED)]),
            "avg_clearance_minutes": 14,
            "manual_baseline_days": 3.5,
        },
        "cases": [c.model_dump(mode="json") for c in cases],
        "pending_approvals": [a.model_dump(mode="json") for a in approvals],
        "lift_bookings": [b.model_dump(mode="json") for b in bookings],
    }


@router.post("/admin/approvals/{approval_id}/decide")
async def decide_approval(approval_id: str, req: ApprovalDecisionRequest) -> Dict[str, Any]:
    with Session(engine) as session:
        apr = session.get(ApprovalRequest, approval_id)
        if not apr:
            raise HTTPException(status_code=404, detail="Approval request not found")
        apr.status = req.decision
        apr.decided_by = req.decided_by
        apr.decision_note = req.note
        apr.decided_at = datetime.now(timezone.utc)
        session.add(apr)

        case = session.get(MoveCase, apr.case_id)
        if case:
            if req.decision == "approved":
                if apr.gate_type == "document_exception":
                    docs = session.exec(
                        select(CaseDocument).where(CaseDocument.case_id == case.id, CaseDocument.status != "verified")
                    ).all()
                    for d in docs:
                        d.status = "verified"
                        session.add(d)
                    if CaseState.VERIFICATION in VALID_TRANSITIONS.get(case.state, []):
                        case.state = CaseState.VERIFICATION
                        case.blocking_reason = None
                elif apr.gate_type == "settlement_deduction":
                    ledgers = session.exec(
                        select(FinancialLedger).where(FinancialLedger.case_id == case.id)
                    ).all()
                    for l in ledgers:
                        l.payment_status = "approved_for_refund"
                        l.approved_by = req.decided_by
                        session.add(l)
                    case.state = CaseState.COMPLETED
                    case.blocking_reason = None
                elif apr.gate_type == "move_clearance":
                    if case.state == CaseState.ESCALATED:
                        case.state = CaseState.APPROVAL
                        case.blocking_reason = None
            else:
                case.state = CaseState.REJECTED
                case.blocking_reason = req.note or "Rejected by Estate Manager"
            session.add(case)
        session.commit()
        case_id = apr.case_id
        gate_type = apr.gate_type

    write_audit_log(
        case_id=case_id,
        actor_type="human",
        actor_name=req.decided_by,
        action=f"hitl_decision_{req.decision}",
        details={"approval_id": approval_id, "gate_type": gate_type, "note": req.note},
    )
    await event_bus.emit(
        case_id,
        "HumanAdminGate",
        "handoff",
        f"{req.decided_by} {req.decision.upper()} {gate_type} ({req.note or 'No extra notes'})",
        details={"approval_id": approval_id, "decision": req.decision},
    )

    if req.decision == "approved" and gate_type in ("document_exception", "move_clearance"):
        await run_autonomous_pipeline(case_id)

    return {"status": req.decision, "approval_id": approval_id, "case_id": case_id}


@router.post("/inspections/{inspection_id}/dispute")
async def dispute_inspection(inspection_id: str, req: DisputeInspectionRequest) -> Dict[str, Any]:
    with Session(engine) as session:
        insp = session.get(InspectionRecord, inspection_id)
        if not insp:
            raise HTTPException(status_code=404, detail="Inspection item not found")
        insp.disputed = True
        insp.dispute_note = req.dispute_note
        session.add(insp)
        session.commit()
        case_id = insp.case_id

    write_audit_log(
        case_id=case_id,
        actor_type="human",
        actor_name="Resident",
        action="dispute_inspection_deduction",
        details={"inspection_id": inspection_id, "note": req.dispute_note},
    )
    await event_bus.emit(
        case_id,
        "InspectionAgent",
        "hitl_required",
        f"Resident disputed snag charge on {insp.room}: '{req.dispute_note}'. Routed to Estate Manager.",
    )
    return {"status": "disputed", "inspection_id": inspection_id}


@router.post("/security/scan")
def security_scan(req: GateScanRequest) -> Dict[str, Any]:
    return validate_gate_pass(qr_token=req.qr_token, scan_action=req.scan_action, guard_name=req.guard_name)


@router.post("/chat")
async def chat_endpoint(req: ChatRequest) -> Dict[str, Any]:
    return await handle_concierge_chat(case_id=req.case_id, message=req.message, language=req.language)


@router.get("/cases/{case_id}/export-dpdp")
def export_dpdp_data(case_id: str) -> Dict[str, Any]:
    """DPDP Act 2023 Right to Access & Data Portability export (all IDs masked)."""
    data = get_case_status(case_id)
    data["dpdp_notice"] = "Exported under Digital Personal Data Protection Act 2023. Sensitive IDs masked."
    return data


@router.websocket("/ws/cases/{case_id}")
async def websocket_case_events(websocket: WebSocket, case_id: str):
    await event_bus.connect(case_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        event_bus.disconnect(case_id, websocket)
