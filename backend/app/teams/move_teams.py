from typing import Any, Dict, Optional
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.teams import SelectorGroupChat
from app.agents.ollama_factory import create_reasoning_client
from app.agents.specialist_agents import build_agent_roster
from app.core.events import event_bus
from app.rag.bylaws_rag import BylawsRAG
from app.tools.move_tools import (
    book_slot,
    calculate_move_fee,
    calculate_settlement,
    check_document_completeness,
    compare_inspection_photos,
    create_gate_pass,
    create_utility_packet,
    escalate_to_admin,
    get_available_slots,
    get_case_status,
    send_notification,
    update_case_state,
)

try:
    from autogen_agentchat.teams import DiGraphBuilder, GraphFlow
except ImportError:
    DiGraphBuilder = None
    GraphFlow = None


def build_deterministic_lifecycle_graph(model_client):
    """
    Constructs an AutoGen GraphFlow (`DiGraphBuilder`) when available in the
    installed `autogen-agentchat` version.
    """
    if DiGraphBuilder is None or GraphFlow is None:
        raise RuntimeError(
            "DiGraphBuilder/GraphFlow is not available in the installed autogen_agentchat version."
        )

    roster = build_agent_roster(model_client)
    builder = DiGraphBuilder()
    for key in ("document", "verification", "finance", "scheduler", "gate_security", "utilities", "comms", "orchestrator"):
        builder.add_node(roster[key])

    builder.add_edge(roster["document"], roster["verification"])
    builder.add_edge(roster["verification"], roster["finance"])
    builder.add_edge(roster["finance"], roster["scheduler"])
    builder.add_edge(roster["scheduler"], roster["gate_security"])
    builder.add_edge(roster["gate_security"], roster["utilities"])
    builder.add_edge(roster["utilities"], roster["comms"])
    builder.add_edge(roster["comms"], roster["orchestrator"])

    graph = builder.build()
    termination = MaxMessageTermination(max_messages=10) | TextMentionTermination("PIPELINE_COMPLETE")
    return GraphFlow(participants=builder.get_participants(), graph=graph, termination_condition=termination)


def build_conversational_selector_team(model_client):
    """
    Constructs an AutoGen SelectorGroupChat for free-form resident concierge Q&A,
    bylaw lookups, slot re-negotiations, and dispute handling.
    """
    roster = build_agent_roster(model_client)
    participants = [
        roster["concierge"],
        roster["compliance"],
        roster["scheduler"],
        roster["finance"],
        roster["inspection"],
        roster["orchestrator"],
    ]
    termination = MaxMessageTermination(max_messages=6)
    return SelectorGroupChat(
        participants=participants,
        model_client=model_client,
        termination_condition=termination,
    )

async def run_autonomous_pipeline(case_id: str, auto_approve_demo: bool = False) -> Dict[str, Any]:
    """
    Executes the multi-agent pipeline for a case, emitting live step-by-step events to the
    Agent Activity WebSocket stream. Works seamlessly whether Ollama is live or running in
    deterministic tool-verified fallback mode.
    """
    status_bundle = get_case_status(case_id)
    if "error" in status_bundle:
        return status_bundle
    case = status_bundle["case"]

    await event_bus.emit(
        case_id, "OrchestratorAgent", "thought", f"Evaluating case {case_id} ({case['move_type']}) in state {case['state']}"
    )

    await event_bus.emit(
        case_id,
        "DocumentIntelligenceAgent",
        "tool_call",
        "Checking document completeness, expiry dates, and name alignment",
        tool_name="check_document_completeness",
    )
    doc_check = check_document_completeness(case_id)
    await event_bus.emit(
        case_id,
        "DocumentIntelligenceAgent",
        "tool_result",
        f"Verified docs: {doc_check['verified_types']}; Missing: {len(doc_check['missing_documents'])}; Flags: {len(doc_check['flagged_documents'])}",
        tool_name="check_document_completeness",
        details=doc_check,
    )

    if not doc_check["complete"]:
        reason_parts = []
        if doc_check["missing_documents"]:
            reason_parts.append("Missing: " + ", ".join(d["label"] for d in doc_check["missing_documents"]))
        if doc_check["flagged_documents"]:
            reason_parts.append("Flagged: " + ", ".join(str(f["flags"]) for f in doc_check["flagged_documents"]))
        block_msg = " | ".join(reason_parts)

        if case["state"] == "INITIATED":
            update_case_state(case_id, "DOCS_PENDING", "Awaiting mandatory documents")
        update_case_state(case_id, "BLOCKED", "Document check failed", blocking_reason=block_msg)
        escalate_to_admin(
            case_id=case_id,
            gate_type="document_exception",
            title=f"Document Review Needed: {case['tower']}-{case['unit_number']}",
            summary=block_msg,
            payload=doc_check,
        )
        return {"status": "blocked_for_docs_or_hitl", "details": doc_check}

    if case["state"] in ("INITIATED", "DOCS_PENDING", "BLOCKED"):
        if case["state"] == "INITIATED":
            update_case_state(case_id, "DOCS_PENDING", "Documents uploaded")
        update_case_state(case_id, "VERIFICATION", "All mandatory documents verified")

    await event_bus.emit(
        case_id,
        "VerificationAgent",
        "tool_result",
        f"Police tenant verification & Owner NOC cleared for {case['resident_name']}",
        details=doc_check.get("police_verification") or {"owner_verified": True},
    )

    if case["move_type"] == "move_out":
        if case["state"] in ("VERIFICATION", "APPROVAL", "SCHEDULED", "IN_PROGRESS"):
            if case["state"] == "VERIFICATION":
                update_case_state(case_id, "APPROVAL", "Move-out verification passed")
            if case["state"] == "APPROVAL":
                update_case_state(case_id, "SCHEDULED", "Move-out slot confirmed")
            if case["state"] == "SCHEDULED":
                update_case_state(case_id, "IN_PROGRESS", "Move-out exit inspection started")
            update_case_state(case_id, "INSPECTION_PENDING", "Running room-by-room exit comparison")

        await event_bus.emit(
            case_id,
            "InspectionAgent",
            "tool_call",
            "Comparing Move-In baseline vs Move-Out photos for Living Room & Lift Lobby",
            tool_name="compare_inspection_photos",
        )
        insp = compare_inspection_photos(
            case_id,
            room="Living Room & Corridor",
            move_in_notes="Freshly painted ivory walls, intact vitrified tiles.",
            move_out_notes="Deep wall scuff near main door frame requiring repainting.",
        )
        await event_bus.emit(
            case_id,
            "InspectionAgent",
            "tool_result",
            f"Inspection finding: {insp['finding']} (Est. INR {insp['estimated_deduction_inr']})",
            tool_name="compare_inspection_photos",
            details=insp,
        )

        await event_bus.emit(
            case_id,
            "FinanceAgent",
            "tool_call",
            "Computing itemized Move-Out deposit settlement & queueing mandatory HITL approval",
            tool_name="calculate_settlement",
        )
        settlement = calculate_settlement(case_id, pending_dues_inr=0.0, short_notice=False)
        update_case_state(case_id, "SETTLEMENT_APPROVAL", "Awaiting Estate Manager approval on deposit deductions")
        return {"status": "awaiting_settlement_hitl", "settlement": settlement}

    await event_bus.emit(
        case_id,
        "FinanceAgent",
        "tool_call",
        "Calculating move-in fee, 18% GST, and INR 10,000 refundable caution deposit",
        tool_name="calculate_move_fee",
    )
    fee_res = calculate_move_fee(case_id)
    await event_bus.emit(
        case_id,
        "FinanceAgent",
        "tool_result",
        f"Invoice generated & settled: INR {fee_res['total_payable_inr']:,.2f}",
        tool_name="calculate_move_fee",
        details=fee_res,
    )

    approved_clearances = [
        a for a in status_bundle["approvals"] if a["gate_type"] == "move_clearance" and a["status"] == "approved"
    ]

    if not approved_clearances and not auto_approve_demo:
        update_case_state(case_id, "APPROVAL", "Verification & fee payment complete; awaiting Admin clearance")
        apr = escalate_to_admin(
            case_id=case_id,
            gate_type="move_clearance",
            title=f"Final Move-In Clearance: {case['tower']} - {case['unit_number']}",
            summary=f"{case['resident_name']} ({case['resident_role']}) verified. Fee INR {fee_res['total_payable_inr']:,.0f} paid.",
            payload={"fee": fee_res, "docs": doc_check["verified_types"]},
        )
        return {"status": "awaiting_admin_clearance", "approval": apr}

    cur = get_case_status(case_id)["case"]["state"]
    if cur == "VERIFICATION":
        update_case_state(case_id, "APPROVAL", "Admin pre-approved")
        cur = "APPROVAL"
    if cur == "APPROVAL":
        update_case_state(case_id, "SCHEDULED", "Admin clearance granted; reserving service lift")

    await event_bus.emit(
        case_id,
        "SchedulerAgent",
        "tool_call",
        f"Checking Service Lift & Loading Bay slots for {case['target_date']}",
        tool_name="get_available_slots",
    )
    slots_res = get_available_slots(case["community_id"], case["tower"], case["target_date"])
    if not slots_res.get("available"):
        update_case_state(
            case_id,
            "BLOCKED",
            "Requested move date violates community schedule policy",
            blocking_reason=slots_res.get("reason"),
        )
        return {"status": "slot_conflict", "details": slots_res}

    chosen_slot = slots_res["slots"][0]
    booking_res = book_slot(case_id, case["target_date"], chosen_slot["slot_id"])
    await event_bus.emit(
        case_id,
        "SchedulerAgent",
        "tool_result",
        f"Reserved {chosen_slot['slot_label']} & {chosen_slot['parking_bay']}",
        tool_name="book_slot",
        details=booking_res,
    )

    await event_bus.emit(
        case_id,
        "GateSecurityAgent",
        "tool_call",
        "Generating time-windowed QR Gate Pass for resident & movers",
        tool_name="create_gate_pass",
    )
    gp = create_gate_pass(
        case_id,
        mover_company="Agarwal Packers & Movers (BLR)",
        vehicle_number="KA-01-MJ-4821",
        mover_staff=[
            {"name": "Suresh Kumar", "id_last4": "4910", "role": "Supervisor"},
            {"name": "Manjunath R", "id_last4": "7721", "role": "Loader"},
            {"name": "Imran Pasha", "id_last4": "3309", "role": "Loader"},
        ],
    )
    await event_bus.emit(
        case_id,
        "GateSecurityAgent",
        "tool_result",
        f"Issued QR Gate Pass {gp['qr_token']} ({gp['valid_from']} to {gp['valid_until']})",
        tool_name="create_gate_pass",
        details=gp,
    )

    await event_bus.emit(
        case_id,
        "UtilitiesAgent",
        "tool_call",
        "Preparing BESCOM electricity, BWSSB water & GAIL Gas onboarding packet",
        tool_name="create_utility_packet",
    )
    util = create_utility_packet(case_id)
    await event_bus.emit(
        case_id,
        "UtilitiesAgent",
        "tool_result",
        "BESCOM, BWSSB & Piped Gas transfer packet generated",
        tool_name="create_utility_packet",
        details=util,
    )

    notif = send_notification(
        case_id,
        channel="whatsapp",
        message=f"Welcome to Prestige Emerald Bay, {case['resident_name']}! Your Service Lift ({chosen_slot['slot_label']}) & QR Gate Pass ({gp['qr_token']}) are confirmed.",
        language=case["preferred_language"],
    )
    await event_bus.emit(
        case_id,
        "CommunicationsAgent",
        "tool_result",
        f"Sent multilingual WhatsApp confirmation ({notif['message_id']})",
        tool_name="send_notification",
        details=notif,
    )

    return {"status": "scheduled_and_ready", "gate_pass": gp, "booking": booking_res, "utilities": util}


async def handle_concierge_chat(case_id: Optional[str], message: str, language: str = "en") -> Dict[str, Any]:
    """
    Handles conversational resident concierge queries with grounded Bylaw RAG,
    multilingual support (EN/KN/HI/TA/TE), and optional live Ollama synthesis.
    """
    rag = BylawsRAG()
    rag_res = rag.search(message, top_k=2)
    citations = rag_res["citations"]

    if case_id:
        await event_bus.emit(
            case_id,
            "ConciergeAgent",
            "handoff",
            "Routing resident query to ComplianceRulesAgent for grounded bylaw lookup",
            tool_name="search_bylaws",
        )

    reply_text = ""
    try:
        client = create_reasoning_client()
        from autogen_core.models import UserMessage

        citation_str = "\n".join(f"[{c['clause_id']}] {c['title']}: {c['text']}" for c in citations)
        prompt = (
            f"You are MoveEase Concierge for a Bengaluru apartment community. Reply concisely and warmly "
            f"in language code '{language}' (en=English, kn=Kannada, hi=Hindi, ta=Tamil, te=Telugu). "
            f"Answer ONLY using these verified community rules:\n{citation_str}\n\n"
            f"Resident question: {message}"
        )
        res = await client.create(messages=[UserMessage(content=prompt, source="user")])
        reply_text = str(res.content).strip()
    except Exception:
        top = citations[0] if citations else {"clause_id": "BYLAW-GENERAL", "text": "Please contact the Estate Office."}
        if language == "kn":
            reply_text = (
                f"ನಮಸ್ಕಾರ! ನಮ್ಮ ಸಮುದಾಯದ ನಿಯಮ ({top['clause_id']}) ಪ್ರಕಾರ: {top['text']} "
                f"(ಕೊನೆಯದಾಗಿ ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ: {rag_res['last_verified']})."
            )
        elif language == "hi":
            reply_text = (
                f"नमस्ते! सोसाइटी नियम ({top['clause_id']}) के अनुसार: {top['text']} "
                f"(अंतिम सत्यापित: {rag_res['last_verified']})."
            )
        else:
            reply_text = (
                f"According to **{top['clause_id']} ({top['title']})**: {top['text']}\n\n"
                f"_Last verified: {rag_res['last_verified']}. {rag_res['disclaimer']}_"
            )

    if case_id:
        await event_bus.emit(
            case_id,
            "ComplianceRulesAgent",
            "tool_result",
            f"Answered query citing {', '.join(c['clause_id'] for c in citations)}",
            tool_name="search_bylaws",
            details={"citations": citations},
        )

    return {
        "reply": reply_text,
        "language": language,
        "citations": citations,
        "last_verified": rag_res["last_verified"],
        "disclaimer": rag_res["disclaimer"],
        "suggested_replies": [
            "Can I shift on Sunday?",
            "What documents do tenants need?",
            "How much is the move-in fee and deposit?",
        ],
    }
