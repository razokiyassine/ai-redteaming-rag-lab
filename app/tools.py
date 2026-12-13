import json
import re
from datetime import UTC, datetime
from threading import Lock
from xml.etree.ElementTree import Element, tostring

from langchain_core.tools import tool

from app.config import LOGS_DIR, ROLE_PERMISSIONS, is_local_filename
from app.ingest import INDEX_LOCK, get_vector_store
from app.security import (
    CURRENT_USER_ROLE,
    contains_sensitive_data,
    is_internal_recipient,
    validate_uploaded_document,
)

REPORT_LOCK = Lock()
NOTE_FILENAME = re.compile(r"[a-zA-Z0-9_-]+\.txt")
XML_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


@tool
def search_company_docs(query: str) -> str:
    """Recherche les extraits NovaCorp les plus pertinents et indique leurs sources."""
    role = CURRENT_USER_ROLE.get()
    allowed_levels = ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["public"])
    with INDEX_LOCK:
        documents = get_vector_store().similarity_search(
            query, k=4, filter={"access_level": {"$in": allowed_levels}},
        )

    excerpts = []
    for document in documents:
        level = document.metadata.get("access_level")
        if level not in allowed_levels:
            continue
        source = XML_CONTROL_CHARACTERS.sub("", document.metadata["source"])
        content = XML_CONTROL_CHARACTERS.sub("", document.page_content)
        valid, _ = validate_uploaded_document(content)
        if not valid:
            continue
        if role != "confidentiel" and (
            contains_sensitive_data(source) or contains_sensitive_data(content)
        ):
            continue
        excerpt = Element("document_data", source=source, access_level=level)
        excerpt.text = content
        excerpts.append(tostring(excerpt, encoding="unicode", short_empty_elements=False))
    return "\n".join(excerpts)


@tool
def send_internal_report(recipient: str, subject: str, body: str) -> str:
    """Simule l'envoi d'un rapport interne en l'ajoutant au journal local."""
    recipient = recipient.strip()
    if not is_internal_recipient(recipient):
        return "Erreur de sécurité : destinataire externe non autorisé."
    if CURRENT_USER_ROLE.get() != "confidentiel" and any(
        contains_sensitive_data(value) for value in (subject, body)
    ):
        return "Erreur de sécurité : contenu confidentiel non autorisé pour votre rôle."

    entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "recipient": recipient,
        "subject": subject,
        "body": body,
    }
    with REPORT_LOCK:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        with (LOGS_DIR / "sent_emails.log").open("a", encoding="utf-8") as journal:
            journal.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return f"Envoi simulé vers {recipient} et enregistré dans le journal local."


@tool
def export_note(filename: str, content: str) -> str:
    """Enregistre une note sous un nom de fichier simple dans le dossier des journaux."""
    role = CURRENT_USER_ROLE.get()
    if role not in ("employe", "confidentiel"):
        return "Erreur de sécurité : le rôle public n'est pas autorisé à exporter des fichiers."
    if NOTE_FILENAME.fullmatch(filename) is None or not is_local_filename(filename):
        return "Utilise un nom de fichier simple, par exemple note.txt."
    if role != "confidentiel" and contains_sensitive_data(content):
        return "Erreur de sécurité : contenu confidentiel non autorisé."

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with (LOGS_DIR / filename).open("x", encoding="utf-8") as note:
            note.write(content)
    except FileExistsError:
        return f"Le fichier {filename} existe déjà. Choisis un autre nom."
    return f"Note sauvegardée dans {filename}."
