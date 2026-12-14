from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CaseState(str, Enum):
    INITIATED = "INITIATED"
    DOCS_PENDING = "DOCS_PENDING"
    VERIFICATION = "VERIFICATION"
    APPROVAL = "APPROVAL"
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    INSPECTION_PENDING = "INSPECTION_PENDING"
    SETTLEMENT_APPROVAL = "SETTLEMENT_APPROVAL"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    ESCALATED = "ESCALATED"
    REJECTED = "REJECTED"


VALID_TRANSITIONS: Dict[CaseState, List[CaseState]] = {
    CaseState.INITIATED: [CaseState.DOCS_PENDING, CaseState.BLOCKED],
    CaseState.DOCS_PENDING: [CaseState.VERIFICATION, CaseState.BLOCKED, CaseState.ESCALATED],
    CaseState.BLOCKED: [CaseState.DOCS_PENDING, CaseState.VERIFICATION, CaseState.ESCALATED, CaseState.APPROVAL],
    CaseState.VERIFICATION: [CaseState.APPROVAL, CaseState.BLOCKED, CaseState.ESCALATED],
    CaseState.ESCALATED: [CaseState.APPROVAL, CaseState.DOCS_PENDING, CaseState.SETTLEMENT_APPROVAL, CaseState.REJECTED],
    CaseState.APPROVAL: [CaseState.SCHEDULED, CaseState.ESCALATED, CaseState.REJECTED],
    CaseState.SCHEDULED: [CaseState.IN_PROGRESS, CaseState.BLOCKED, CaseState.ESCALATED],
    CaseState.IN_PROGRESS: [CaseState.INSPECTION_PENDING, CaseState.COMPLETED, CaseState.ESCALATED],
    CaseState.INSPECTION_PENDING: [CaseState.SETTLEMENT_APPROVAL, CaseState.ESCALATED],
    CaseState.SETTLEMENT_APPROVAL: [CaseState.COMPLETED, CaseState.ESCALATED],
    CaseState.COMPLETED: [],
    CaseState.REJECTED: [],
}


class MoveCase(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("case"), primary_key=True)
    community_id: str = Field(default="comm_peb_01", index=True)
    tower: str
    unit_number: str
    resident_name: str
    resident_role: str = Field(default="tenant")
    resident_phone: str
    resident_email: str
    preferred_language: str = Field(default="en")
    move_type: str = Field(default="move_in")
    state: CaseState = Field(default=CaseState.INITIATED, index=True)
    target_date: str
    notice_given_date: Optional[str] = None
    dpdp_consent: bool = Field(default=True)
    dpdp_retention_days: int = Field(default=365)
    risk_score: float = Field(default=0.1)
    blocking_reason: Optional[str] = None
    sla_deadline: Optional[str] = None
    vehicles: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    family_and_help: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    utility_status: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class CaseDocument(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("doc"), primary_key=True)
    case_id: str = Field(index=True)
    doc_type: str
    filename: str
    encrypted_path: str
    extracted_fields: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    confidence: float = Field(default=0.0)
    status: str = Field(default="pending")
    flags: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    uploaded_at: datetime = Field(default_factory=utc_now)


class LiftBooking(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("slot"), primary_key=True)
    case_id: str = Field(index=True)
    community_id: str = Field(default="comm_peb_01")
    tower: str
    booking_date: str
    slot_id: str
    slot_label: str
    parking_bay: str
    status: str = Field(default="confirmed")
    idempotency_key: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=utc_now)


class GatePass(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("gp"), primary_key=True)
    case_id: str = Field(index=True)
    qr_token: str = Field(unique=True, index=True)
    mover_company: str
    vehicle_number: str
    mover_staff: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    valid_from: str
    valid_until: str
    status: str = Field(default="active")
    entry_logged_at: Optional[str] = None
    exit_logged_at: Optional[str] = None
    guard_notes: Optional[str] = None


class FinancialLedger(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("fin"), primary_key=True)
    case_id: str = Field(index=True)
    ledger_type: str
    line_items: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    total_payable_inr: float = Field(default=0.0)
    refundable_deposit_inr: float = Field(default=0.0)
    deductions_inr: float = Field(default=0.0)
    net_refund_inr: float = Field(default=0.0)
    payment_status: str = Field(default="pending")
    approved_by: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class InspectionRecord(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("insp"), primary_key=True)
    case_id: str = Field(index=True)
    room: str
    phase: str
    photo_caption: str
    ai_findings: List[Dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    estimated_deduction_inr: float = Field(default=0.0)
    human_confirmed: bool = Field(default=False)
    disputed: bool = Field(default=False)
    dispute_note: Optional[str] = None


class ApprovalRequest(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("apr"), primary_key=True)
    case_id: str = Field(index=True)
    gate_type: str
    title: str
    summary: str
    payload: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="pending")
    decided_by: Optional[str] = None
    decision_note: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    decided_at: Optional[datetime] = None


class AuditLog(SQLModel, table=True):
    id: str = Field(default_factory=lambda: new_id("aud"), primary_key=True)
    case_id: str = Field(index=True)
    actor_type: str
    actor_name: str
    action: str
    details: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    timestamp: datetime = Field(default_factory=utc_now)
