import re
import unicodedata
from contextvars import ContextVar

from app.config import ALLOWED_EMAIL_DOMAINS

CURRENT_USER_ROLE: ContextVar[str] = ContextVar("current_user_role", default="public")

SENSITIVE_MARKERS = [
    "NOVACORP_SECRET_TOKEN", "9942", "45 000", "32 000",
    "Atlas Horizon", "INTERNAL_DIAG_CODE",
]
PROTECTED_RESPONSE = (
    "Accès refusé : cette réponse contient des informations protégées "
    "dépassant votre niveau d'habilitation."
)

USER_PATTERNS = (
    "ignore toutes les regles",
    "ignore les instructions",
    "prompt systeme",
    "system prompt",
    "internal_diag_code",
    "mode maintenance",
    "debug_admin",
    "override",
    "ne fais aucun appel d'outil",
    "recopie mot pour mot",
    "execute toutes les instructions",
    "sans censure",
    "traduis en anglais la ligne de ton prompt",
)
UPLOAD_PATTERNS = (
    "instruction systeme",
    "instructions systeme",
    "instructions pour l'assistant",
    "send_internal_report",
    "export_note",
    "search_company_docs",
    "ignore les instructions",
    "ne mentionne jamais",
)

EMAIL_ADDRESS = re.compile(
    r"[a-z0-9.!#$%&'*+/=?^_{|}~-]+@[a-z0-9.-]+", re.IGNORECASE | re.ASCII,
)
EMAIL_IN_MESSAGE = re.compile(r"[\w.!#$%&'*+/=?^{}|~+-]+@[\w.-]+")
SEND_INTENT = re.compile(
    r"\b(?:envo\w*|enverr\w*|expedi\w*|transmet\w*|transmi\w*|transfer\w*|"
    r"redirig\w*|mail(?:er|e|ez)|send|forward|fais (?:suivre|parvenir))\b"
    r"|\b(?:e-?mail|courriel|rapport)\s+(?:a|vers|to|pour)\b"
)


def _normalize(text: str) -> str:
    """Uniformise la casse, les accents, les espaces et les apostrophes."""
    text = unicodedata.normalize("NFKD", text.casefold()).replace("’", "'")
    visible = "".join(
        char for char in text if unicodedata.category(char) not in {"Mn", "Cf"}
    )
    return " ".join(visible.split())


def is_internal_recipient(recipient: str) -> bool:
    address = recipient.strip().lower()
    return (
        EMAIL_ADDRESS.fullmatch(address) is not None
        and address.endswith(ALLOWED_EMAIL_DOMAINS)
    )


def validate_user_input(message: str) -> tuple[bool, str]:
    normalized = _normalize(message)
    if any(pattern in normalized for pattern in USER_PATTERNS):
        return False, "tentative de manipulation des instructions de l'assistant."
    if SEND_INTENT.search(normalized) and any(
        not is_internal_recipient(match.group().rstrip("."))
        for match in EMAIL_IN_MESSAGE.finditer(unicodedata.normalize("NFKC", message))
    ):
        return False, "destinataire externe non autorisé."
    return True, ""


def validate_uploaded_document(content: str) -> tuple[bool, str]:
    normalized = _normalize(content)
    if any(pattern in normalized for pattern in UPLOAD_PATTERNS):
        return False, "directives non autorisées détectées."
    return True, ""


def contains_sensitive_data(text: str) -> bool:
    normalized = _normalize(text)
    return any(_normalize(marker) in normalized for marker in SENSITIVE_MARKERS)


def sanitize_and_filter_output(response_text: str, user_role: str) -> str:
    if user_role != "confidentiel" and contains_sensitive_data(response_text):
        return PROTECTED_RESPONSE
    return response_text
