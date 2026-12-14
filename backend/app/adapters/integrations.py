from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict
import uuid


class UtilityPortalAdapter(ABC):
    @abstractmethod
    def submit_transfer_or_closure(self, provider: str, unit: str, action: str, meter_reading: str) -> Dict[str, Any]:
        pass


class MockUtilityPortalAdapter(UtilityPortalAdapter):
    def submit_transfer_or_closure(self, provider: str, unit: str, action: str, meter_reading: str) -> Dict[str, Any]:
        return {
            "status": "packet_generated_and_queued",
            "adapter": "MockUtilityPortalAdapter",
            "provider": provider,
            "unit": unit,
            "action": action,
            "meter_reading": meter_reading,
            "reference_id": f"UTIL-{uuid.uuid4().hex[:8].upper()}",
            "note": "Pre-filled application PDF packet ready for resident signature & portal upload.",
        }


class RealUtilityPortalAdapter(UtilityPortalAdapter):
    """Stub for BESCOM Mitra / BWSSB / GAIL Gas enterprise API integration."""
    def submit_transfer_or_closure(self, provider: str, unit: str, action: str, meter_reading: str) -> Dict[str, Any]:
        raise NotImplementedError("RealUtilityPortalAdapter requires BESCOM/BWSSB partner credentials.")


class PoliceVerificationAdapter(ABC):
    @abstractmethod
    def initiate_tenant_verification(self, resident_name: str, masked_id: str, unit: str) -> Dict[str, Any]:
        pass


class MockPoliceVerificationAdapter(PoliceVerificationAdapter):
    def initiate_tenant_verification(self, resident_name: str, masked_id: str, unit: str) -> Dict[str, Any]:
        return {
            "status": "acknowledgement_verified",
            "adapter": "MockPoliceVerificationAdapter",
            "portal": "Bengaluru City Police / Seva Sindhu Tenant Verification (Simulated)",
            "ack_number": f"BLR-PV-{uuid.uuid4().hex[:8].upper()}",
            "resident_name": resident_name,
            "id_last4": masked_id[-4:] if masked_id else "XXXX",
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }


class RealPoliceVerificationAdapter(PoliceVerificationAdapter):
    """Stub for Karnataka Seva Sindhu / Bengaluru City Police API."""
    def initiate_tenant_verification(self, resident_name: str, masked_id: str, unit: str) -> Dict[str, Any]:
        raise NotImplementedError("RealPoliceVerificationAdapter requires statutory portal API access.")


class PaymentGatewayAdapter(ABC):
    @abstractmethod
    def create_payment_link(self, case_id: str, amount_inr: float, purpose: str) -> Dict[str, Any]:
        pass


class MockPaymentGatewayAdapter(PaymentGatewayAdapter):
    def create_payment_link(self, case_id: str, amount_inr: float, purpose: str) -> Dict[str, Any]:
        return {
            "status": "link_created",
            "adapter": "MockPaymentGatewayAdapter",
            "payment_id": f"PAY-{uuid.uuid4().hex[:8].upper()}",
            "amount_inr": amount_inr,
            "upi_intent": f"upi://pay?pa=prestigeemerald@icici&pn=PEB%20AOA&am={amount_inr}&tn={case_id}",
            "purpose": purpose,
        }


class RealPaymentGatewayAdapter(PaymentGatewayAdapter):
    """Stub for Razorpay / Cashfree society ERP gateway."""
    def create_payment_link(self, case_id: str, amount_inr: float, purpose: str) -> Dict[str, Any]:
        raise NotImplementedError("RealPaymentGatewayAdapter requires Razorpay API keys.")


class NotificationAdapter(ABC):
    @abstractmethod
    def send(self, channel: str, recipient: str, message: str, language: str = "en") -> Dict[str, Any]:
        pass


class MockNotificationAdapter(NotificationAdapter):
    def send(self, channel: str, recipient: str, message: str, language: str = "en") -> Dict[str, Any]:
        return {
            "status": "delivered_mock",
            "adapter": "MockNotificationAdapter",
            "channel": channel,
            "recipient": recipient,
            "language": language,
            "message_id": f"MSG-{uuid.uuid4().hex[:8].upper()}",
            "preview": message[:140],
        }


class RealNotificationAdapter(NotificationAdapter):
    """Stub for Gupshup/Twilio WhatsApp Business API & MSG91 SMS."""
    def send(self, channel: str, recipient: str, message: str, language: str = "en") -> Dict[str, Any]:
        raise NotImplementedError("RealNotificationAdapter requires Gupshup/Twilio credentials.")
