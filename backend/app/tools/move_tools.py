from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import uuid
from sqlmodel import Session, select
from app.adapters.integrations import (
    MockNotificationAdapter,
    MockPaymentGatewayAdapter,
    MockPoliceVerificationAdapter,
    MockUtilityPortalAdapter,
)
from app.core.config import load_community_config
from app.core.database import engine
from app.core.events import event_bus
from app.core.security import mask_sensitive_ids, sanitize_untrusted_document_text
from app.models.domain import (
    ApprovalRequest,
    AuditLog,
    CaseDocument,
    CaseState,
    FinancialLedger,
    GatePass,
    InspectionRecord,
    LiftBooking,
    MoveCase,
    VALID_TRANSITIONS,
)
from app.rag.bylaws_rag import BylawsRAG


def write_audit_log(
    case_id: str,
    actor_type: str,
    actor_name: str,
    action: str,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Appends an immutable audit trail entry for every agent, system, or human action."""
    with Session(engine) as session:
        entry = AuditLog(
            case_id=case_id,
            actor_type=actor_type,
            actor_name=actor_name,
            action=action,
            details=details or {},
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return {
            "audit_id": entry.id,
            "case_id": case_id,
            "actor": f"{actor_type}:{actor_name}",
            "action": action,
            "timestamp": entry.timestamp.isoformat(),
        }


def get_case_status(case_id: str) -> Dict[str, Any]:
    """Fetches full current case state, documents, bookings, gate pass, financials, and blockers."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        docs = session.exec(select(CaseDocument).where(CaseDocument.case_id == case_id)).all()
        bookings = session.exec(select(LiftBooking).where(LiftBooking.case_id == case_id)).all()
        passes = session.exec(select(GatePass).where(GatePass.case_id == case_id)).all()
        ledgers = session.exec(select(FinancialLedger).where(FinancialLedger.case_id == case_id)).all()
        approvals = session.exec(select(ApprovalRequest).where(ApprovalRequest.case_id == case_id)).all()
        inspections = session.exec(select(InspectionRecord).where(InspectionRecord.case_id == case_id)).all()

        return {
            "case": case.model_dump(mode="json"),
            "documents": [d.model_dump(mode="json") for d in docs],
            "bookings": [b.model_dump(mode="json") for b in bookings],
            "gate_passes": [p.model_dump(mode="json") for p in passes],
            "financials": [l.model_dump(mode="json") for l in ledgers],
            "approvals": [a.model_dump(mode="json") for a in approvals],
            "inspections": [i.model_dump(mode="json") for i in inspections],
        }


def update_case_state(
    case_id: str,
    new_state: str,
    reason: str,
    actor_name: str = "OrchestratorAgent",
    blocking_reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Validates and transitions a MoveCase through the deterministic state machine."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        target = CaseState(new_state)
        if target == case.state:
            return {"status": "no_op_idempotent", "state": case.state.value}
        allowed = VALID_TRANSITIONS.get(case.state, [])
        if target not in allowed:
            return {
                "error": f"Illegal state transition {case.state.value} -> {target.value}",
                "allowed_next": [s.value for s in allowed],
            }
        prev = case.state.value
        case.state = target
        case.blocking_reason = blocking_reason if target in (CaseState.BLOCKED, CaseState.ESCALATED) else None
        case.updated_at = datetime.now(timezone.utc)
        session.add(case)
        session.commit()

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name=actor_name,
        action="state_transition",
        details={"from": prev, "to": target.value, "reason": reason, "blocking_reason": blocking_reason},
    )
    event_bus.emit_sync(
        case_id=case_id,
        agent_name=actor_name,
        event_type="state_change",
        summary=f"Transitioned case from {prev} -> {target.value}: {reason}",
        details={"from": prev, "to": target.value, "blocking_reason": blocking_reason},
    )
    return {"status": "transitioned", "from": prev, "to": target.value}


def extract_document_fields(
    case_id: str,
    doc_type: str,
    raw_ocr_text: str,
    filename: str = "uploaded_doc.pdf",
) -> Dict[str, Any]:
    """
    Sanitizes untrusted OCR/vision text against prompt injection, masks Aadhaar/PAN,
    validates expiry & name consistency against the case resident, and persists extraction.
    """
    safe_wrapped_text = sanitize_untrusted_document_text(raw_ocr_text)
    masked_clean = mask_sensitive_ids(raw_ocr_text)

    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}

        flags: List[str] = []
        confidence = 0.94

        if "[REDACTED_INSTRUCTION_LIKE_TEXT]" in safe_wrapped_text:
            flags.append("SECURITY_PROMPT_INJECTION_DETECTED")
            confidence = 0.25

        lower_txt = masked_clean.lower()
        if "expired" in lower_txt or "2024-" in lower_txt or "2025-01" in lower_txt:
            flags.append("DOCUMENT_EXPIRED_OR_STALE")
            confidence = min(confidence, 0.45)

        first_name = case.resident_name.split()[0].lower()
        if first_name not in lower_txt and doc_type in ("rental_agreement", "govt_id", "police_verification"):
            flags.append("RESIDENT_NAME_MISMATCH")
            confidence = min(confidence, 0.52)

        if len(masked_clean.strip()) < 25:
            flags.append("LOW_OCR_TEXT_DENSITY")
            confidence = min(confidence, 0.40)

        extracted = {
            "resident_on_doc": case.resident_name if "RESIDENT_NAME_MISMATCH" not in flags else "Unverified Name",
            "unit": f"{case.tower} - {case.unit_number}",
            "masked_excerpt": masked_clean[:220],
            "doc_type": doc_type,
        }

        status = "verified" if (confidence >= 0.80 and not flags) else "low_confidence"
        doc = CaseDocument(
            case_id=case_id,
            doc_type=doc_type,
            filename=filename,
            encrypted_path=f"enc://{case_id}/{filename}",
            extracted_fields=extracted,
            confidence=confidence,
            status=status,
            flags=flags,
        )
        session.add(doc)
        session.commit()
        session.refresh(doc)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="DocumentIntelligenceAgent",
        action="extract_document_fields",
        details={"doc_type": doc_type, "confidence": confidence, "status": status, "flags": flags},
    )
    return {
        "document_id": doc.id,
        "doc_type": doc_type,
        "status": status,
        "confidence": confidence,
        "flags": flags,
        "extracted_fields": extracted,
    }


def check_document_completeness(case_id: str) -> Dict[str, Any]:
    """Checks uploaded verified documents against the community YAML checklist for the case type."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        cfg = load_community_config(case.community_id)
        checklist_key = (
            "move_out"
            if case.move_type == "move_out"
            else ("tenant_move_in" if case.resident_role == "tenant" else "owner_move_in")
        )
        required_docs = cfg["documents"][checklist_key]
        uploaded = session.exec(select(CaseDocument).where(CaseDocument.case_id == case_id)).all()

    verified_types = {d.doc_type for d in uploaded if d.status == "verified"}
    flagged_docs = [
        {"doc_type": d.doc_type, "flags": d.flags, "confidence": d.confidence}
        for d in uploaded
        if d.status != "verified"
    ]
    missing = [r for r in required_docs if r["required"] and r["type"] not in verified_types]

    police_check = None
    if "police_verification" in verified_types:
        police_check = MockPoliceVerificationAdapter().initiate_tenant_verification(
            case.resident_name, "XXXX-XXXX-8842", f"{case.tower}-{case.unit_number}"
        )

    complete = len(missing) == 0 and len(flagged_docs) == 0
    return {
        "complete": complete,
        "missing_documents": missing,
        "flagged_documents": flagged_docs,
        "verified_types": list(verified_types),
        "police_verification": police_check,
    }


def search_bylaws(query: str, community_id: str = "comm_peb_01") -> Dict[str, Any]:
    """Retrieves cited community bylaw clauses and rule parameters from YAML config."""
    rag = BylawsRAG(community_id=community_id)
    return rag.search(query=query, top_k=3)


def get_available_slots(community_id: str, tower: str, target_date: str) -> Dict[str, Any]:
    """
    Computes valid service-lift & loading-bay slots for a date, enforcing Sunday bans,
    festival blackouts, per-tower limits, and community-wide quotas.
    """
    cfg = load_community_config(community_id)
    mr = cfg["move_rules"]
    dt = datetime.strptime(target_date, "%Y-%m-%d")
    day_name = dt.strftime("%A")

    if day_name == "Sunday" and not mr.get("sunday_moves_allowed", False):
        next_mon = (dt + timedelta(days=1)).strftime("%Y-%m-%d")
        return {
            "available": False,
            "reason": f"Sunday moves are prohibited under BYLAW-4.2. {mr.get('sunday_exception_policy')}",
            "suggested_alternative_date": next_mon,
            "slots": [],
        }

    if target_date in mr.get("festival_blackout_dates", []):
        next_day = (dt + timedelta(days=1)).strftime("%Y-%m-%d")
        return {
            "available": False,
            "reason": f"{target_date} is a declared festival blackout date under BYLAW-4.2.",
            "suggested_alternative_date": next_day,
            "slots": [],
        }

    with Session(engine) as session:
        existing = session.exec(
            select(LiftBooking).where(
                LiftBooking.community_id == community_id,
                LiftBooking.booking_date == target_date,
                LiftBooking.status == "confirmed",
            )
        ).all()

    available_slots: List[Dict[str, Any]] = []
    for idx, s in enumerate(mr["slots"]):
        tower_count = sum(1 for b in existing if b.tower == tower and b.slot_id == s["id"])
        comm_count = sum(1 for b in existing if b.slot_id == s["id"])
        if tower_count < mr["max_concurrent_moves_per_tower"] and comm_count < mr["max_concurrent_moves_community"]:
            available_slots.append(
                {
                    "slot_id": s["id"],
                    "slot_label": s["label"],
                    "booking_date": target_date,
                    "parking_bay": f"Loading Bay G2-{idx + 1}",
                    "reason": f"Service Lift available for {tower}; {mr['max_concurrent_moves_community'] - comm_count} community slots open.",
                }
            )

    return {
        "available": len(available_slots) > 0,
        "date": target_date,
        "day_of_week": day_name,
        "slots": available_slots,
    }


def book_slot(
    case_id: str,
    booking_date: str,
    slot_id: str,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Idempotently books a service-lift slot and commercial loading bay after re-verifying quotas."""
    idem = idempotency_key or f"{case_id}:{booking_date}:{slot_id}"
    with Session(engine) as session:
        existing_idem = session.exec(select(LiftBooking).where(LiftBooking.idempotency_key == idem)).first()
        if existing_idem:
            return {"status": "already_booked_idempotent", "booking": existing_idem.model_dump(mode="json")}

        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}

    avail = get_available_slots(case.community_id, case.tower, booking_date)
    matched = next((s for s in avail.get("slots", []) if s["slot_id"] == slot_id), None)
    if not matched:
        return {
            "error": avail.get("reason") or f"Slot {slot_id} on {booking_date} is unavailable due to quota/blackout.",
            "alternatives": avail.get("slots", []),
        }

    with Session(engine) as session:
        booking = LiftBooking(
            case_id=case_id,
            community_id=case.community_id,
            tower=case.tower,
            booking_date=booking_date,
            slot_id=slot_id,
            slot_label=matched["slot_label"],
            parking_bay=matched["parking_bay"],
            idempotency_key=idem,
        )
        session.add(booking)
        session.commit()
        session.refresh(booking)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="SchedulerAgent",
        action="book_slot",
        details={"booking_date": booking_date, "slot_id": slot_id, "parking_bay": matched["parking_bay"]},
    )
    return {"status": "booked", "booking": booking.model_dump(mode="json")}


def calculate_move_fee(case_id: str) -> Dict[str, Any]:
    """Deterministic Python calculator for Move-In fees, GST, and refundable caution deposit."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        cfg = load_community_config(case.community_id)
        fees = cfg["fees_inr"]

        base_fee = fees["tenant_move_in_fee"] if case.resident_role == "tenant" else fees["owner_move_in_fee"]
        gst = round(base_fee * fees["gst_rate"], 2)
        deposit = float(fees["refundable_caution_deposit"])
        total = round(base_fee + gst + deposit, 2)

        line_items = [
            {"item": f"AOA Move-In Shifting Fee ({case.resident_role.title()})", "amount_inr": float(base_fee), "refundable": False},
            {"item": f"GST ({int(fees['gst_rate'] * 100)}%) on Shifting Fee", "amount_inr": gst, "refundable": False},
            {"item": "Refundable Common-Area Caution Deposit", "amount_inr": deposit, "refundable": True},
        ]

        ledger = FinancialLedger(
            case_id=case_id,
            ledger_type="move_in_invoice",
            line_items=line_items,
            total_payable_inr=total,
            refundable_deposit_inr=deposit,
            payment_status="paid",
        )
        session.add(ledger)
        session.commit()
        session.refresh(ledger)

    pay_link = MockPaymentGatewayAdapter().create_payment_link(case_id, total, "Move-In Fee & Caution Deposit")
    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="FinanceAgent",
        action="calculate_move_fee",
        details={"total_payable_inr": total, "deposit_inr": deposit},
    )
    return {
        "ledger_id": ledger.id,
        "line_items": line_items,
        "total_payable_inr": total,
        "payment_gateway": pay_link,
    }


def calculate_settlement(
    case_id: str,
    pending_dues_inr: float = 0.0,
    short_notice: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic move-out deposit settlement calculator. Sums verified/flagged inspection
    deductions + dues + move-out fee, and creates a mandatory HITL ApprovalRequest.
    """
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        cfg = load_community_config(case.community_id)
        fees = cfg["fees_inr"]
        inspections = session.exec(
            select(InspectionRecord).where(InspectionRecord.case_id == case_id, InspectionRecord.phase == "move_out")
        ).all()

        deposit = float(fees["refundable_caution_deposit"])
        move_out_fee = float(fees["move_out_fee"])
        gst = round(move_out_fee * fees["gst_rate"], 2)

        deduction_items: List[Dict[str, Any]] = [
            {"item": "AOA Move-Out Administrative & Lift Padding Fee", "amount_inr": move_out_fee, "source": "BYLAW-6.2"},
            {"item": "GST (18%) on Move-Out Fee", "amount_inr": gst, "source": "Tax Rule"},
        ]
        if pending_dues_inr > 0:
            deduction_items.append({"item": "Pending Maintenance / Utility Arrears", "amount_inr": pending_dues_inr, "source": "ERP Ledger"})
        if short_notice:
            penalty = float(cfg["move_rules"]["short_notice_penalty_inr"])
            deduction_items.append({"item": "Short-Notice Move-Out Penalty (<30 days)", "amount_inr": penalty, "source": "BYLAW-6.2"})

        for insp in inspections:
            if insp.estimated_deduction_inr > 0:
                deduction_items.append(
                    {
                        "item": f"Snag Damage: {insp.room} ({insp.photo_caption})",
                        "amount_inr": float(insp.estimated_deduction_inr),
                        "source": f"Inspection #{insp.id}",
                        "human_confirmed": insp.human_confirmed,
                    }
                )

        total_deductions = round(sum(d["amount_inr"] for d in deduction_items), 2)
        net_refund = round(max(0.0, deposit - total_deductions), 2)

        ledger = FinancialLedger(
            case_id=case_id,
            ledger_type="move_out_settlement",
            line_items=deduction_items,
            refundable_deposit_inr=deposit,
            deductions_inr=total_deductions,
            net_refund_inr=net_refund,
            payment_status="pending_hitl_approval",
        )
        session.add(ledger)

        approval = ApprovalRequest(
            case_id=case_id,
            gate_type="settlement_deduction",
            title=f"Approve Move-Out Deposit Settlement ({case.tower} - {case.unit_number})",
            summary=f"Caution Deposit INR {deposit:,.0f} less INR {total_deductions:,.0f} deductions = Net Refund INR {net_refund:,.0f}.",
            payload={
                "ledger_id": ledger.id,
                "deposit_inr": deposit,
                "deductions": deduction_items,
                "total_deductions_inr": total_deductions,
                "net_refund_inr": net_refund,
            },
        )
        session.add(approval)
        session.commit()
        session.refresh(ledger)
        session.refresh(approval)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="FinanceAgent",
        action="calculate_settlement",
        details={"total_deductions_inr": total_deductions, "net_refund_inr": net_refund, "approval_id": approval.id},
    )
    event_bus.emit_sync(
        case_id=case_id,
        agent_name="FinanceAgent",
        event_type="hitl_required",
        summary=f"Created HITL approval {approval.id} for deposit settlement (Net Refund: INR {net_refund:,.0f})",
        tool_name="calculate_settlement",
        details={"approval_id": approval.id, "net_refund_inr": net_refund},
    )
    return {
        "ledger_id": ledger.id,
        "approval_id": approval.id,
        "deposit_inr": deposit,
        "deductions": deduction_items,
        "total_deductions_inr": total_deductions,
        "net_refund_inr": net_refund,
    }


def compare_inspection_photos(
    case_id: str,
    room: str,
    move_in_notes: str,
    move_out_notes: str,
) -> Dict[str, Any]:
    """
    Compares move-in baseline vs move-out exit condition notes/vision output and maps
    chargeable damage to the community's YAML schedule. Always marks human_confirmed=False.
    """
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        cfg = load_community_config(case.community_id)
        schedule = cfg["fees_inr"]["damage_deduction_schedule"]

        out_lower = move_out_notes.lower()
        in_lower = move_in_notes.lower()
        deduction = 0.0
        severity = "none"
        finding_desc = "Condition matches move-in baseline; normal wear and tear."

        if ("scuff" in out_lower or "deep scratch" in out_lower or "paint" in out_lower) and "scuff" not in in_lower:
            deduction = float(schedule["corridor_wall_scuff_repaint"])
            severity = "chargeable_damage"
            finding_desc = "Fresh wall gouge/scuffing not present in move-in baseline photo; requires touch-up repainting."
        elif ("chip" in out_lower or "cracked tile" in out_lower) and "chip" not in in_lower:
            deduction = float(schedule["lobby_tile_chip"])
            severity = "chargeable_damage"
            finding_desc = "Chipped vitrified floor tile observed at exit compared to intact move-in photo."
        elif "lift" in out_lower and "tear" in out_lower:
            deduction = float(schedule["lift_padding_tear"])
            severity = "chargeable_damage"
            finding_desc = "Service lift protective padding torn during shifting."

        record = InspectionRecord(
            case_id=case_id,
            room=room,
            phase="move_out",
            photo_caption=move_out_notes[:120],
            ai_findings=[{"severity": severity, "description": finding_desc, "baseline": move_in_notes[:100]}],
            estimated_deduction_inr=deduction,
            human_confirmed=False,
        )
        session.add(record)
        session.commit()
        session.refresh(record)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="InspectionAgent",
        action="compare_inspection_photos",
        details={"room": room, "severity": severity, "estimated_deduction_inr": deduction},
    )
    return {
        "inspection_id": record.id,
        "room": room,
        "severity": severity,
        "finding": finding_desc,
        "estimated_deduction_inr": deduction,
        "requires_human_confirmation": True,
    }


def create_gate_pass(
    case_id: str,
    mover_company: str,
    vehicle_number: str,
    mover_staff: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Issues a time-windowed QR Gate Pass for Security & Vendor portals."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        booking = session.exec(
            select(LiftBooking).where(LiftBooking.case_id == case_id, LiftBooking.status == "confirmed")
        ).first()
        valid_date = booking.booking_date if booking else case.target_date
        slot_window = booking.slot_label if booking else "09:00 AM - 06:00 PM"

        qr_token = f"PEB-QR-{case.unit_number}-{uuid.uuid4().hex[:6].upper()}"
        gp = GatePass(
            case_id=case_id,
            qr_token=qr_token,
            mover_company=mover_company,
            vehicle_number=vehicle_number.upper(),
            mover_staff=mover_staff,
            valid_from=f"{valid_date} 08:45",
            valid_until=f"{valid_date} 18:15",
            status="active",
        )
        session.add(gp)
        session.commit()
        session.refresh(gp)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="GateSecurityAgent",
        action="create_gate_pass",
        details={"qr_token": qr_token, "mover_company": mover_company, "slot": slot_window},
    )
    return {
        "gate_pass_id": gp.id,
        "qr_token": qr_token,
        "valid_from": gp.valid_from,
        "valid_until": gp.valid_until,
        "slot_window": slot_window,
    }


def validate_gate_pass(
    qr_token: str,
    scan_action: str = "entry",
    guard_name: str = "Guard Ramesh",
) -> Dict[str, Any]:
    """Validates a QR gate pass for Security PWA and timestamps entry/exit."""
    with Session(engine) as session:
        gp = session.exec(select(GatePass).where(GatePass.qr_token == qr_token)).first()
        if not gp:
            return {"cleared": False, "status": "INVALID_TOKEN", "reason": "QR token not found in community registry."}
        case = session.get(MoveCase, gp.case_id)
        if not case or case.state in (CaseState.BLOCKED, CaseState.REJECTED, CaseState.ESCALATED):
            return {
                "cleared": False,
                "status": "HOLD",
                "reason": f"Case is currently {case.state.value if case else 'MISSING'}. Contact Estate Manager.",
            }
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        if scan_action == "entry":
            gp.status = "checked_in"
            gp.entry_logged_at = now_str
            if case.state == CaseState.SCHEDULED:
                case.state = CaseState.IN_PROGRESS
        elif scan_action == "exit":
            gp.status = "checked_out"
            gp.exit_logged_at = now_str
            if case.state == CaseState.IN_PROGRESS and case.move_type == "move_in":
                case.state = CaseState.COMPLETED
        session.add(gp)
        session.add(case)
        session.commit()

    write_audit_log(
        case_id=gp.case_id,
        actor_type="security",
        actor_name=guard_name,
        action=f"gate_scan_{scan_action}",
        details={"qr_token": qr_token, "gp_status": gp.status},
    )
    return {
        "cleared": True,
        "status": "CLEARED",
        "qr_token": qr_token,
        "case_id": gp.case_id,
        "resident_name": case.resident_name,
        "unit": f"{case.tower} - {case.unit_number}",
        "move_type": case.move_type,
        "mover_company": gp.mover_company,
        "vehicle_number": gp.vehicle_number,
        "mover_staff": gp.mover_staff,
        "valid_window": f"{gp.valid_from} to {gp.valid_until}",
        "gp_status": gp.status,
        "entry_logged_at": gp.entry_logged_at,
        "exit_logged_at": gp.exit_logged_at,
    }


def create_utility_packet(case_id: str, meter_reading: str = "14280 kWh") -> Dict[str, Any]:
    """Generates pre-filled BESCOM, BWSSB, Piped Gas & ISP transfer/closure packets."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        cfg = load_community_config(case.community_id)
        utils = cfg["utilities"]
        action = "name_transfer_connection" if case.move_type == "move_in" else "final_reading_closure"
        adapter = MockUtilityPortalAdapter()

        packet = {
            "electricity": adapter.submit_transfer_or_closure(utils["electricity_provider"], case.unit_number, action, meter_reading),
            "water": adapter.submit_transfer_or_closure(utils["water_provider"], case.unit_number, action, "Sub-meter OK"),
            "gas": adapter.submit_transfer_or_closure(utils["gas_provider"], case.unit_number, action, "Piped Valve Checked"),
            "broadband_options": utils["isp_partners"],
        }
        case.utility_status = packet
        session.add(case)
        session.commit()

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="UtilitiesAgent",
        action="create_utility_packet",
        details={"action": action, "meter_reading": meter_reading},
    )
    return {"case_id": case_id, "action": action, "packet": packet}


def send_notification(
    case_id: str,
    channel: str,
    message: str,
    language: str = "en",
) -> Dict[str, Any]:
    """Sends a mocked WhatsApp/SMS/Email notification to the case resident."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        recipient = case.resident_phone if channel in ("whatsapp", "sms") else case.resident_email

    res = MockNotificationAdapter().send(channel=channel, recipient=recipient, message=message, language=language)
    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="CommunicationsAgent",
        action="send_notification",
        details={"channel": channel, "language": language, "message_id": res["message_id"]},
    )
    return res


def escalate_to_admin(
    case_id: str,
    gate_type: str,
    title: str,
    summary: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Creates a Human-in-the-Loop ApprovalRequest and moves case to ESCALATED/APPROVAL."""
    with Session(engine) as session:
        case = session.get(MoveCase, case_id)
        if not case:
            return {"error": f"Case {case_id} not found"}
        apr = ApprovalRequest(
            case_id=case_id,
            gate_type=gate_type,
            title=title,
            summary=summary,
            payload=payload or {},
        )
        session.add(apr)
        if case.state not in (CaseState.ESCALATED, CaseState.APPROVAL, CaseState.SETTLEMENT_APPROVAL):
            if CaseState.ESCALATED in VALID_TRANSITIONS.get(case.state, []):
                case.state = CaseState.ESCALATED
                case.blocking_reason = title
        session.add(case)
        session.commit()
        session.refresh(apr)

    write_audit_log(
        case_id=case_id,
        actor_type="agent",
        actor_name="OrchestratorAgent",
        action="escalate_to_admin",
        details={"approval_id": apr.id, "gate_type": gate_type, "title": title},
    )
    event_bus.emit_sync(
        case_id=case_id,
        agent_name="OrchestratorAgent",
        event_type="hitl_required",
        summary=f"Escalated to Admin HITL: {title}",
        tool_name="escalate_to_admin",
        details={"approval_id": apr.id, "summary": summary},
    )
    return {"approval_id": apr.id, "status": "pending_human_decision"}
