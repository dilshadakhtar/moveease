from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DocumentExtractionOutput(BaseModel):
    doc_type: str = Field(description="Classified document type")
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    flags: List[str] = Field(default_factory=list)
    requires_human_review: bool = False


class ComplianceCitation(BaseModel):
    clause_id: str
    title: str
    snippet: str


class ComplianceOutput(BaseModel):
    allowed: bool
    answer: str
    citations: List[ComplianceCitation] = Field(default_factory=list)
    last_verified: str
    disclaimer: str
    escalate_to_human: bool = False


class SlotOption(BaseModel):
    slot_id: str
    slot_label: str
    booking_date: str
    parking_bay: str
    reason: str


class SchedulerOutput(BaseModel):
    recommended_slots: List[SlotOption]
    conflict_notes: Optional[str] = None


class InspectionComparisonOutput(BaseModel):
    room: str
    damage_detected: bool
    severity: str = Field(description="none | minor wear | chargeable damage")
    description: str
    confidence: float = Field(ge=0.0, le=1.0)
    matched_schedule_key: Optional[str] = None
    suggested_deduction_inr: float = 0.0
    requires_human_approval: bool = True


class OrchestratorOutput(BaseModel):
    next_state: str
    next_agent: str
    rationale: str
    blocking_reason: Optional[str] = None
    requires_hitl: bool = False


class ConciergeOutput(BaseModel):
    language: str = Field(default="en")
    reply: str
    handoff_to: Optional[str] = None
    suggested_replies: List[str] = Field(default_factory=list)
