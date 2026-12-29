from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="Highwatch AI - RAG System",
    description="AI-powered Google Drive knowledge assistant",
    version="1.0.0"
)


class Question(BaseModel):
    query: str


@app.get("/")
def home():
    return {"message": "RAG Server is running"}


@app.post("/sync-drive")
def sync_drive():
    return {"message": "Drive sync endpoint ready"}


@app.post("/ask")
def ask_question(request: Question):
    return {"query": request.query}