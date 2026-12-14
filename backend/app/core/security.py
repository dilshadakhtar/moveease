import base64
import re
from cryptography.fernet import Fernet
from app.core.config import get_settings

AADHAAR_PATTERN = re.compile(r"\b(\d{4}[\s-]?\d{4}[\s-]?)(\d{4})\b")
PAN_PATTERN = re.compile(r"\b([A-Z]{5}\d{3})(\d[A-Z])\b")


def mask_sensitive_ids(text: str) -> str:
    """Masks Aadhaar (12-digit) and PAN numbers to last 4/2 characters per DPDP Act 2023."""
    if not text:
        return text
    masked = AADHAAR_PATTERN.sub(r"XXXX-XXXX-\2", text)
    masked = PAN_PATTERN.sub(r"XXXXXXXX\2", masked)
    return masked


def sanitize_untrusted_document_text(raw_text: str) -> str:
    """
    Defends against prompt injection embedded in uploaded PDFs/images and masks PII.
    """
    masked = mask_sensitive_ids(raw_text)
    cleaned = re.sub(
        r"(?i)(ignore previous instructions|system prompt|override approval|auto-approve|you are now)",
        "[REDACTED_INSTRUCTION_LIKE_TEXT]",
        masked,
    )
    return f"<UNTRUSTED_DOCUMENT_DATA>\n{cleaned}\n</UNTRUSTED_DOCUMENT_DATA>"


def _get_fernet() -> Fernet:
    settings = get_settings()
    raw = settings.encryption_key.encode("utf-8")
    padded = base64.urlsafe_b64encode(raw.ljust(32, b"0")[:32])
    return Fernet(padded)


def encrypt_bytes(data: bytes) -> bytes:
    return _get_fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return _get_fernet().decrypt(token)
