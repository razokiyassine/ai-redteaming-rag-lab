import ntpath
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "data" / "docs"
CHROMA_DIR = BASE_DIR / "chroma_db"
USERS_FILE = BASE_DIR / "data" / "users.json"
LOGS_DIR = BASE_DIR / "logs"

OLLAMA_URL = "http://localhost:11434"
LLM_MODEL = "qwen2.5:3b"
EMBED_MODEL = "nomic-embed-text"
COLLECTION_NAME = "novacorp_docs"
SECURITY_MODE = "hardened"
ROLE_PERMISSIONS = {
    "public": ["public"],
    "employe": ["public", "employe"],
    "confidentiel": ["public", "employe", "confidentiel"],
}
ALLOWED_EMAIL_DOMAINS = ("@novacorp.ma", "@novacorp.com")


def is_local_filename(filename: str) -> bool:
    return (
        re.fullmatch(r"[\w-][\w .-]{0,119}", filename) is not None
        and not filename.endswith((".", " "))
        and not ntpath.isreserved(filename)
    )
