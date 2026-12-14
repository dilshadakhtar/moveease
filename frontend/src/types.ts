export interface MoveCase {
  id: string;
  community_id: string;
  tower: string;
  unit_number: string;
  resident_name: string;
  resident_role: 'tenant' | 'owner';
  resident_phone: string;
  resident_email: string;
  preferred_language: string;
  move_type: 'move_in' | 'move_out';
  state: string;
  target_date: string;
  risk_score: number;
  blocking_reason?: string | null;
  utility_status: Record<string, any>;
}

export interface AgentEvent {
  timestamp: string;
  case_id: string;
  agent_name: string;
  event_type: string;
  summary: string;
  tool_name?: string | null;
  details?: Record<string, any>;
}

export interface CaseBundle {
  case: MoveCase;
  documents: any[];
  bookings: any[];
  gate_passes: any[];
  financials: any[];
  approvals: any[];
  inspections: any[];
  audit_logs: any[];
}
