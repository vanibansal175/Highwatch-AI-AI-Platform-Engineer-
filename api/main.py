import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from googleapiclient.errors import HttpError
from google.auth.exceptions import GoogleAuthError
from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault(
    "GOOGLE_APPLICATION_CREDENTIALS",
    str(Path.home() / ".config/highwatch/credentials.json"),
)
from connectors.google_drive import drive, local
from search import vector_store as store, rag

app = FastAPI(title="Highwatch AI - RAG System")


@app.get("/")
def home():
    return {
        "documents": len(store.current.docs),
        "chunks": len(store.current.rows),
        "embeddings": store.MODEL,
        "llm": rag.LLM,
        "docs": "/docs",
    }


def publish(items, source):
    try:
        result = store.sync(items, source)
    except HttpError as exc:
        raise HTTPException(
            502,
            f"Drive reported {exc.resp.status}. Check the folder ID, Viewer access and Drive API enablement.",
        )
    except (GoogleAuthError, ValueError, KeyError):
        raise HTTPException(503, "Check service account JSON and model configuration.")
    except FileNotFoundError:
        raise HTTPException(
            503, "Check credential path, Poppler and Tesseract installation."
        )
    except rag.httpx.HTTPError:
        raise HTTPException(502, "Check Ollama and the embedding model.")
    rag.answer.cache_clear()
    return result


class Question(BaseModel):
    query: str = Field(min_length=1, max_length=1500, pattern=r"\S")
    file_name: str | None = None


@app.post("/sync-drive")
def sync_drive():
    if not all(
        os.getenv(k) for k in ["DRIVE_FOLDER_ID", "GOOGLE_APPLICATION_CREDENTIALS"]
    ):
        raise HTTPException(503, "Configure Drive folder and service account first")
    return publish(drive(), "gdrive")


@app.post("/sync-local")
def sync_local():
    path = os.getenv("SAMPLE_DIR")
    if not path or not Path(path).is_dir():
        raise HTTPException(503, "Configure SAMPLE_DIR first")
    return publish(local(path), "local")


@app.post("/ask")
def ask(question: Question):
    snapshot = store.current
    if not snapshot.rows:
        raise HTTPException(409, "Sync documents first")
    try:
        return rag.answer(snapshot, question.query.strip(), question.file_name)
    except (rag.httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(
            502, "Check Ollama availability, model names and JSON response"
        )
