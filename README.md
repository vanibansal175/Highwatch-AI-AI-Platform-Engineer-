# Highwatch AI | Google Drive RAG

Ask questions about a single shared folder and get answers with file citations. FastAPI listens only on localhost. Inference runs locally with Ollama, Nomic Embed Text and Qwen 2.5 1.5B. Use Python 3.12 and one server worker.

## Run on macOS

Install Homebrew first. Run from the repository root. The launcher checks Python 3.12, Poppler, Tesseract and the virtual environment, installs missing dependencies and pulls missing models for local or Drive mode. Stop any previous server on port 8000 before launching. The first model download is about 1.3 GB.

| Command | Use | Endpoint to call first |
| --- | --- | --- |
| bash run.sh drive | Real Google Drive and Ollama | POST /sync-drive |
| bash run.sh local | Sample files with Ollama | POST /sync-local |
| bash run.sh demo | Lexical search, raw passages, no LLM | POST /sync-local |
| bash run.sh test | Isolated regression suite, simulated Drive and LLM | None |

For sample runs, leave the provided nimbus_sample_data ZIP or extracted folder in Downloads. Alternatively set SAMPLE_DIR to the absolute path of drive_upload. The test suite expects the sibling sync_changes folder. Local indexing never modifies the original files. The data folder is generated and excluded from Git.

## Connect Drive

1. Enable Google Drive API. Create a service account with no project roles. Keep its JSON key outside the repo at ~/.config/highwatch/credentials.json with owner-only permissions. Alternatively export GOOGLE_APPLICATION_CREDENTIALS in the shell.
2. Create Nimbus_RAG_Test in Drive. Upload the six folders inside drive_upload. Convert Leave_Policy.docx and Compliance_Policy.docx to native Google Docs and remove the two DOCX originals. Keep sync_changes outside this folder.
3. Run `bash run.sh drive`. Share only Nimbus_RAG_Test as Viewer with the service account email printed by the launcher. Paste the folder URL when prompted. The ID is saved to .env. If already configured, the prompt is skipped. Edit DRIVE_FOLDER_ID there to change the source.
4. Visit http://127.0.0.1:8000/docs or run these commands in a second terminal.

```bash
curl -sS -X POST http://127.0.0.1:8000/sync-drive
curl -sS http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"query":"What is our refund policy?"}'
curl -sS http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"query":"What is the hotel limit for G7 in Tier 2?","file_name":"Travel_Expense_Policy.pdf"}'
.venv/bin/python evaluate.py > before.jsonl
```

Expected refund example, with wording dependent on the model

```json
{"answer":"Customers may request a refund within 14 days of delivery.","sources":["Refund_Policy.pdf"]}
```

Check for INR 6,400 for the hotel, 45 days from invoice date for Kaveri, and empty sources for CEO salary and stock options. GET / reports active models and counts. The initial fixture normally indexes nine documents. The empty text, PNG, corrupt PDF and locked PDF are reported as skips. See verification.txt for the offline checks.

## Exercise incremental sync

Replace Refund_Policy.pdf using Drive's Manage versions, rename IT_Security_SOP.txt to SOP-SEC-014.txt, and trash the native Leave_Policy. Repeat POST /sync-drive and run `.venv/bin/python evaluate.py > after.jsonl`. Check for 10 days, the new SOP citation and no intern entitlement. Sync again to check reuse. The local test performs these changes in a disposable copy.

## Troubleshooting

- 403 or 404 from Drive usually means the wrong account, API configuration or missing folder share.
- 409 indicates no documents have been indexed. Inspect sync output and confirm the correct folder.
- For model errors check `ollama list` and the server logs. Override EMBED_MODEL or LLM_MODEL by exporting the variables before launching. Sync again when changing models.
- Linux users should install Python 3.12 with venv, poppler-utils, tesseract-ocr and Ollama manually before running the same launcher.

## Architecture and tradeoffs

- connectors/google_drive.py walks paginated folders, exports native Docs as DOCX and reads binary files. Archive and Restricted folders are excluded by name. This is a demo rule, not user-specific access control.
- processing/parser.py and processing/chunker.py use Poppler, Tesseract on pages with no text, DOCX table headers and a Latin-1 fallback. Sections and complete lines are grouped around 850 characters. Long lines overlap by 100 characters. Table recognition is heuristic. Invalid files are reported and skipped.
- embedding/model.py batches up to 32 texts. search/vector_store.py stores normalized vectors, chunks and metadata in data/index-MODE.json and rebuilds FAISS IndexFlatIP on load. Each sync replaces the active corpus. It lists all files but reuses unchanged versions. A rename triggers reprocessing. Failed downloads abort publication. Parsing failures remove affected documents. A lock serializes syncs and an atomic file replacement publishes completed data.
- api/main.py serves synchronous handlers in FastAPI's thread pool. search/rag.py combines cosine similarity with token overlap, optionally filters by exact filename, and sends up to four passages to Ollama. The code cites the top file directly and restricts generation to passages from that file. Unsupported numbers trigger an extractive fallback. A 128-entry memory cache is cleared on sync.
- Full ranking and JSON storage suit small folders. The prompt and line filter reduce injection risk but cannot guarantee faithful answers. Review evidence manually. No API authentication, encryption at rest or per-user isolation. Keep the server private. Delete the local index when changing users. Do not commit credentials, documents or index files.
