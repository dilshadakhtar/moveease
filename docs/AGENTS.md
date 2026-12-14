# MoveEase Agent Roster & Responsibilities (AutoGen 0.4+)

All 12 agents run locally on Ollama via `OllamaChatCompletionClient` with explicit `ModelInfo` and Pydantic-validated output schemas:
1. `ConciergeAgent` — Multilingual resident entry point (EN/KN/HI/TA/TE)
2. `OrchestratorAgent` — Owns `MoveCase` state machine & stall detection
3. `DocumentIntelligenceAgent` — Extracts fields, masks sensitive IDs, checks expiry & prompt injections
4. `ComplianceRulesAgent` — RAG over community YAML bylaws with citations & verification timestamps
5. `VerificationAgent` — Validates police tenant verification, NOC & identity consistency
6. `SchedulerAgent` — Books Service Lift & Loading Bay slots enforcing quotas & blackouts
7. `FinanceAgent` — Deterministic Python math for fees, GST, deposits & settlement deductions
8. `UtilitiesAgent` — Generates BESCOM, BWSSB, GAIL Gas & ISP transfer/closure packets
9. `InspectionAgent` — Compares move-in vs move-out photos/notes against damage schedule
10. `GateSecurityAgent` — Issues time-windowed QR gate passes & logs Security PWA scans
11. `CommunicationsAgent` — Sends multilingual WhatsApp/SMS/Email updates via adapter interface
12. `HumanAdminGate` — AutoGen `UserProxyAgent` for mandatory human approval on exceptions & deductions
