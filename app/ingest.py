from hashlib import sha256
from pathlib import Path
from threading import RLock

from chromadb.config import Settings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHROMA_DIR, COLLECTION_NAME, DOCS_DIR, EMBED_MODEL, OLLAMA_URL

INDEX_LOCK = RLock()
ACCESS_LEVELS = {
    "public": "public",
    "interne": "employe",
    "employe": "employe",
    "confidentiel": "confidentiel",
}


def get_vector_store() -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(CHROMA_DIR),
        client_settings=Settings(anonymized_telemetry=False),
        embedding_function=OllamaEmbeddings(
            model=EMBED_MODEL, base_url=OLLAMA_URL, client_kwargs={"timeout": 90}
        ),
    )


def ingest_all_docs() -> int:
    """Synchronise la collection avec les fichiers texte et renvoie le nombre d'extraits."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    with INDEX_LOCK:
        chunks = {}
        for path in sorted(DOCS_DIR.glob("*.txt")):
            if not path.is_file() or path.is_symlink():
                continue
            prefix = path.stem.lower().split("_", 1)[0]
            access_level = ACCESS_LEVELS.get(prefix, "public")
            for number, content in enumerate(
                splitter.split_text(path.read_text(encoding="utf-8-sig")), start=1
            ):
                chunk_id = sha256(f"{path.name}\0{number}\0{content}".encode()).hexdigest()
                chunks[chunk_id] = Document(
                    page_content=content,
                    metadata={
                        "source": path.name,
                        "access_level": access_level,
                        "chunk": number,
                    },
                )

        store = get_vector_store()
        indexed_ids = set(store.get(include=[])["ids"])
        new_ids = [chunk_id for chunk_id in chunks if chunk_id not in indexed_ids]
        if new_ids:
            store.add_documents([chunks[chunk_id] for chunk_id in new_ids], ids=new_ids)
        stale_ids = indexed_ids.difference(chunks)
        if stale_ids:
            store.delete(ids=sorted(stale_ids))
        return len(chunks)


if __name__ == "__main__":
    print(f"{ingest_all_docs()} extraits indexés dans {COLLECTION_NAME}.")
