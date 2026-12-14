# Prompt Engineering & Safety Guardrails

- All uploaded document text is wrapped in `<UNTRUSTED_DOCUMENT_DATA>` delimiters and stripped of instruction-override strings.
- Sensitive IDs are masked before persistence or context injection.
- `generate_validated_json()` enforces Pydantic v2 schemas with bounded retries for local Ollama models.
