from typing import Any, Dict, List
import math
import httpx
from app.core.config import get_settings, load_community_config


class BylawsRAG:
    """
    Lightweight local RAG over community YAML bylaws & move rules.
    Uses Ollama `nomic-embed-text` when available, with deterministic lexical fallback
    so offline/CI environments always retrieve grounded citations without failing.
    """

    def __init__(self, community_id: str = "comm_peb_01") -> None:
        self.community_id = community_id
        self.config = load_community_config(community_id)
        self.chunks = self._build_chunks()

    def _build_chunks(self) -> List[Dict[str, str]]:
        chunks: List[Dict[str, str]] = []
        for clause in self.config.get("bylaws_clauses", []):
            chunks.append(
                {
                    "clause_id": clause["clause_id"],
                    "title": clause["title"],
                    "text": clause["text"],
                }
            )
        mr = self.config.get("move_rules", {})
        chunks.append(
            {
                "clause_id": "RULE-SCHEDULE",
                "title": "Allowed Days, Hours & Quotas",
                "text": (
                    f"Allowed days: {', '.join(mr.get('allowed_days', []))}. "
                    f"Sunday moves allowed: {mr.get('sunday_moves_allowed')}. "
                    f"Exception policy: {mr.get('sunday_exception_policy')}. "
                    f"Service lift hours: {mr.get('service_lift_hours', {}).get('start')} to "
                    f"{mr.get('service_lift_hours', {}).get('end')}. "
                    f"Festival blackout dates: {', '.join(mr.get('festival_blackout_dates', []))}."
                ),
            }
        )
        fees = self.config.get("fees_inr", {})
        chunks.append(
            {
                "clause_id": "RULE-FEES",
                "title": "Move-In/Out Fees & Caution Deposit",
                "text": (
                    f"Tenant move-in fee: INR {fees.get('tenant_move_in_fee')}, "
                    f"Owner move-in fee: INR {fees.get('owner_move_in_fee')}, "
                    f"Move-out fee: INR {fees.get('move_out_fee')}, "
                    f"Refundable caution deposit: INR {fees.get('refundable_caution_deposit')}, "
                    f"GST rate: {int(fees.get('gst_rate', 0.18) * 100)}%."
                ),
            }
        )
        return chunks

    def _embed_ollama(self, text: str) -> List[float] | None:
        settings = get_settings()
        try:
            resp = httpx.post(
                f"{settings.ollama_base_url}/api/embeddings",
                json={"model": settings.ollama_embed_model, "prompt": text},
                timeout=3.0,
            )
            if resp.status_code == 200:
                return resp.json().get("embedding")
        except Exception:
            return None
        return None

    @staticmethod
    def _cosine(a: List[float], b: List[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb + 1e-9)

    def search(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        q_emb = self._embed_ollama(query)
        scored: List[tuple[float, Dict[str, str]]] = []
        q_terms = set(query.lower().replace("?", "").split())

        for ch in self.chunks:
            combined = f"{ch['title']} {ch['text']}".lower()
            lexical_hits = sum(1 for t in q_terms if len(t) > 2 and t in combined)
            score = float(lexical_hits)
            if q_emb is not None:
                c_emb = self._embed_ollama(combined)
                if c_emb is not None:
                    score += 5.0 * self._cosine(q_emb, c_emb)
            scored.append((score, ch))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [item[1] for item in scored[:top_k]]
        return {
            "citations": top,
            "last_verified": self.config.get("last_verified", "2026-11-15"),
            "disclaimer": self.config.get("regulatory_disclaimer", ""),
        }
