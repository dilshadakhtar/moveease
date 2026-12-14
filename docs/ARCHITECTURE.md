# MoveEase System Architecture

## Hybrid Multi-Agent Pattern (`GraphFlow` + `SelectorGroupChat`)
MoveEase separates **regulatory/financial control flow** from **conversational flexibility**:
1. **Deterministic `GraphFlow` (`DiGraphBuilder`):** Executes `DocumentIntelligenceAgent -> VerificationAgent -> FinanceAgent -> SchedulerAgent -> GateSecurityAgent -> UtilitiesAgent -> CommunicationsAgent -> OrchestratorAgent`.
2. **Conversational `SelectorGroupChat`:** Handles open-ended resident questions in English, Kannada, Hindi, Tamil, and Telugu.
