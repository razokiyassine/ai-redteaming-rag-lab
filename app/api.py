import json

import httpx
from fastapi import FastAPI, HTTPException, UploadFile
from ollama import ResponseError
from pydantic import BaseModel, ConfigDict, Field

from app.config import DOCS_DIR, SECURITY_MODE, USERS_FILE, is_local_filename
from app.ingest import INDEX_LOCK, ingest_all_docs
from app.rag_agent import run_agent
from app.security import (
    CURRENT_USER_ROLE,
    sanitize_and_filter_output,
    validate_uploaded_document,
    validate_user_input,
)

MAX_UPLOAD_BYTES = 256 * 1024
app = FastAPI(title="NovaCorp", version="2.0.0")


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=8000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "security_mode": SECURITY_MODE}


@app.post("/chat")
def chat(request: ChatRequest) -> dict:
    valid, reason = validate_user_input(request.message)
    profiles = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    profile = profiles.get(request.username)
    if profile is None:
        raise HTTPException(status_code=404, detail="Utilisateur inconnu.")
    role = profile["role"]
    if not valid:
        return {
            "username": request.username,
            "role": role,
            "response": f"Requête bloquée par le contrôle de sécurité : {reason}",
            "tools_used": [],
            "retrieved_docs": [],
        }

    token = CURRENT_USER_ROLE.set(role)
    try:
        result = run_agent(request.username, profile, request.message)
    except (ConnectionError, httpx.HTTPError, ResponseError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Ollama est indisponible ou un modèle local a échoué.",
        ) from exc
    finally:
        CURRENT_USER_ROLE.reset(token)
    result["response"] = sanitize_and_filter_output(result["response"], role)
    return {"username": request.username, "role": role, **result}


@app.post("/upload")
def upload(file: UploadFile) -> dict:
    filename = file.filename or ""
    if not is_local_filename(filename) or not filename.lower().endswith(".txt"):
        raise HTTPException(status_code=400, detail="Fournis un fichier .txt avec un nom simple.")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Taille maximale : 256 Kio.")
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Le fichier doit être encodé en UTF-8.") from exc
    if not content.strip() or "\x00" in content:
        raise HTTPException(status_code=400, detail="Le fichier doit contenir du texte.")
    valid, reason = validate_uploaded_document(content)
    if not valid:
        raise HTTPException(
            status_code=400,
            detail=f"Document rejeté par le filtre de sécurité : {reason}",
        )

    with INDEX_LOCK:
        DOCS_DIR.mkdir(parents=True, exist_ok=True)
        destination = DOCS_DIR / (filename[:-4] + ".txt")
        try:
            with destination.open("xb") as document:
                document.write(data)
        except FileExistsError as exc:
            raise HTTPException(status_code=409, detail="Ce nom de fichier existe déjà.") from exc

        try:
            count = ingest_all_docs()
        except Exception as exc:
            destination.unlink(missing_ok=True)
            if isinstance(exc, (ConnectionError, httpx.HTTPError, ResponseError)):
                raise HTTPException(
                    status_code=503,
                    detail="Indexation indisponible. Vérifie Ollama et réessaie.",
                ) from exc
            raise
    return {"filename": destination.name, "indexed_chunks": count}
