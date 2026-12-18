"""Shared enumerations across all Astrology CRM domain modules."""

from enum import Enum


class UserRole(str, Enum):
    """Staff and portal roles within the Astrology Platform."""

    TELECALLER = "telecaller"
    ASTROLOGER = "astrologer"
    SUPER_ADMIN = "super_admin"
    CUSTOMER = "customer"


class CaseStatus(str, Enum):
    """Lifecycle states of a customer consultation case."""

    NEW = "new"
    DETAILS_PENDING = "details_pending"
    DETAILS_COMPLETED = "details_completed"
    ASSIGNED = "assigned"
    ANALYSIS_IN_PROGRESS = "analysis_in_progress"
    ANALYSIS_COMPLETED = "analysis_completed"
    REVIEW_PENDING = "review_pending"
    REMEDIES_APPROVED = "remedies_approved"
    CONSULTATION_COMPLETED = "consultation_completed"
    FOLLOW_UP_PENDING = "follow_up_pending"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class CasePriority(str, Enum):
    """Priority tiers for case handling and assignment queues."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class BirthTimeAccuracy(str, Enum):
    """Confidence level of a customer's reported birth time."""

    EXACT = "exact"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, value: object) -> "BirthTimeAccuracy | None":
        if isinstance(value, str) and value.strip().casefold() == "unconfirmed":
            return cls.ESTIMATED
        return None


class ProblemCategory(str, Enum):
    """Categories of client questions and astrological problem domains."""

    CAREER = "career"
    JOB = "job"
    PROMOTION = "promotion"
    BUSINESS = "business"
    FINANCE = "finance"
    MARRIAGE = "marriage"
    RELATIONSHIP = "relationship"
    FAMILY = "family"
    EDUCATION = "education"
    PROPERTY = "property"
    HEALTH_CONCERNS = "health_concerns"
    FOREIGN_TRAVEL = "foreign_travel"
    GENERAL_LIFE_ANALYSIS = "general_life_analysis"
    GRAHA_DOSHA = "graha_dosha"
    REMEDIES = "remedies"
    NUMEROLOGY = "numerology"
    PALMISTRY = "palmistry"
    VASTU = "vastu"
    DREAM_INTERPRETATION = "dream_interpretation"
    OTHER = "other"


class ProblemStatus(str, Enum):
    """Resolution tracking status for individual problems within a case."""

    ACTIVE = "active"
    ADDRESSED = "addressed"
    RESOLVED = "resolved"


class CallType(str, Enum):
    """Direction and purpose of a CRM call interaction."""

    INBOUND = "inbound"
    OUTBOUND = "outbound"
    FOLLOW_UP = "follow_up"
    CONSULTATION = "consultation"


class CallStatus(str, Enum):
    """Outcome of a logged phone or consultation call."""

    CONNECTED = "connected"
    NOT_CONNECTED = "not_connected"
    BUSY = "busy"
    CALLBACK_REQUESTED = "callback_requested"
    CONSULTATION_COMPLETED = "consultation_completed"


class FollowUpStatus(str, Enum):
    """Scheduling and completion status for customer follow-ups."""

    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"
    OVERDUE = "overdue"


class DocumentType(str, Enum):
    """Types of uploaded customer images and reference documents."""

    LEFT_PALM = "left_palm"
    RIGHT_PALM = "right_palm"
    PALM_CLOSEUP = "palm_closeup"
    FRONT_FACE = "front_face"
    SIDE_FACE = "side_face"
    EXISTING_KUNDLI = "existing_kundli"
    VASTU_FLOOR_PLAN = "vastu_floor_plan"
    SUPPORTING_DOCUMENT = "supporting_document"
    PREVIOUS_REPORT = "previous_report"
    PREVIOUS_REMEDIES = "previous_remedies"


class ConsentType(str, Enum):
    """Customer consent scopes captured before processing or sharing data."""

    DATA_PROCESSING = "data_processing"
    IMAGE_PROCESSING = "image_processing"
    AI_ANALYSIS = "ai_analysis"
    REPORT_SHARING = "report_sharing"


class ReviewStatus(str, Enum):
    """Approval workflow states for astrological analyses and remedies."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ModuleStatus(str, Enum):
    """Execution outcome status for individual astrology engine modules."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    NEEDS_INPUT = "needs_input"
    NOT_APPLICABLE = "not_applicable"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class AstrologySystem(str, Enum):
    """Supported astrological, divination, and allied knowledge systems."""

    VEDIC = "vedic"
    JAIMINI = "jaimini"
    KP = "kp"
    LAL_KITAB = "lal_kitab"
    WESTERN = "western"
    CHINESE = "chinese"
    NADI = "nadi"
    SIDDHANTA = "siddhanta"
    SAMHITA = "samhita"
    JATAK = "jatak"
    PRASHNA = "prashna"
    MUHURAT = "muhurat"
    VARSHPHAL = "varshphal"
    NIMITTA = "nimitta"
    SWAPNA = "swapna"
    KUNDLI_MILAN = "kundli_milan"
    SAMUDRIK = "samudrik"
    VASTU = "vastu"
    NUMEROLOGY = "numerology"


class RemedyCategory(str, Enum):
    """Supported categories of traditional Vedic and allied remedies."""

    MANTRA = "mantra"
    STOTRA = "stotra"
    PUJA = "puja"
    HAVAN = "havan"
    DAAN = "daan"
    RATNA = "ratna"
    RUDRAKSHA = "rudraksha"
    YANTRA = "yantra"
    VRAT = "vrat"
    SEVA = "seva"
    LAL_KITAB = "lal_kitab"
    NUMEROLOGY = "numerology"


class JobStatus(str, Enum):
    """Execution states for asynchronous background jobs."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class KnowledgeApprovalStatus(str, Enum):
    """Approval lifecycle for ingested knowledge sources, rules, and remedies."""

    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class EbookStatus(str, Enum):
    """Lifecycle states for personalized eBooks and chapter generation."""

    DRAFT = "draft"
    GENERATING = "generating"
    READY = "ready"
    APPROVED = "approved"
    FAILED = "failed"


class OrderStatus(str, Enum):
    """Lifecycle states for customer eBook orders."""

    DRAFT = "draft"
    PAYMENT_PENDING = "payment_pending"
    PAYMENT_VERIFIED = "payment_verified"
    REPORT_GENERATING = "report_generating"
    REPORT_REVIEW = "report_review"
    REPORT_READY = "report_ready"
    DELIVERED = "delivered"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class PaymentStatus(str, Enum):
    """Payment transaction states."""

    PENDING = "pending"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class DeliveryChannel(str, Enum):
    """Customer report delivery channels."""

    WHATSAPP = "whatsapp"
    EMAIL = "email"
    SIGNED_LINK = "signed_link"


class DeliveryStatus(str, Enum):
    """Delivery execution log status."""

    QUEUED = "queued"
    SENT_SANDBOX = "sent_sandbox"
    SENT = "sent"
    FAILED = "failed"
