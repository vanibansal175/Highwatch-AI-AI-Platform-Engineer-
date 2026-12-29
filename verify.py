"""Run against disposable copies of supplied data. No credentials or LLM required."""

import os
import shutil
import tempfile
import sys
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

base = Path(sys.argv[1])
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "files"
    shutil.copytree(base / "drive_upload", root)
    os.environ.update(
        LLM_MODEL="extract",
        EMBED_MODEL="hash",
        SAMPLE_DIR=str(root),
        INDEX_PATH=tmp + "/db.json",
    )
    from api.main import app, store, rag

    client = TestClient(app)

    def ask(q, **kwargs):
        return (
            client.post("/ask", json=dict(query=q, **kwargs)).raise_for_status().json()
        )

    def sync():
        return client.post("/sync-local").raise_for_status().json()

    assert client.post("/ask", json={"query": " "}).status_code == 422
    assert client.post("/ask", json={"query": "refund"}).status_code == 409
    result = sync()
    print(result)
    assert result["indexed"] == 9 and len(result["skipped"]) == 4
    assert sync()["reused"] == 9
    store.current = store.load()
    queries = [
        s[2:]
        for s in (base / "README.txt").read_text().splitlines()
        if s.startswith("- ")
    ]
    checks = [
        "14 days",
        "30 June",
        "Intern, Earned: 6",
        "G7, Tier 2, Hotel (INR): 6400",
        "2 hours",
        "security incidents",
        "25,000",
        "45 days",
        "Tuesday and Friday",
        None,
        None,
    ]
    for q, expected in zip(queries, checks, strict=True):
        out = ask(q)
        assert expected in out["answer"] if expected else not out["sources"], out
        assert "365 days" not in out["answer"]
        print(q, out["sources"], expected)
    assert not ask("refund", file_name="Supplier_Email.txt")["sources"]
    assert "£2" in ask("Nimbus Fridays")["answer"]
    shutil.copyfile(
        base / "sync_changes/Refund_Policy.pdf", root / "Policies/Refund_Policy.pdf"
    )
    (root / "SOPs/IT_Security_SOP.txt").rename(root / "SOPs/SOP-SEC-014.txt")
    (root / "HR/Leave_Policy.docx").unlink()
    print(sync())
    assert "10 days" in ask(queries[0])["answer"]
    assert ask(queries[4])["sources"] == ["SOP-SEC-014.txt"]
    assert not ask(queries[2])["sources"]

    with patch.object(rag, "LLM", "mock"), patch.object(rag.httpx, "post") as post:
        post.return_value.raise_for_status.return_value.json.return_value = {
            "message": {"content": "10 days"}
        }
        assert ask("refund window")["sources"] == ["Refund_Policy.pdf"]
        assert "10 days" in post.call_args.kwargs["json"]["messages"][1]["content"]
    with (
        patch.dict(
            os.environ, DRIVE_FOLDER_ID="root", GOOGLE_APPLICATION_CREDENTIALS="mock"
        ),
        patch("connectors.google_drive.Credentials"),
        patch("connectors.google_drive.build") as build,
    ):
        files = build.return_value.files.return_value
        files.list.return_value.execute.side_effect = [
            dict(
                files=[
                    dict(
                        id="folder",
                        name="HR",
                        mimeType="application/vnd.google-apps.folder",
                    )
                ]
            ),
            dict(
                files=[
                    dict(
                        id="abc",
                        name="Leave",
                        mimeType="application/vnd.google-apps.document",
                        version="1",
                    )
                ]
            ),
        ]
        files.export_media.return_value.execute.return_value = (
            base / "drive_upload/HR/Leave_Policy.docx"
        ).read_bytes()
        assert client.post("/sync-drive").json()["indexed"] == 1
        assert ask(queries[2])["sources"] == ["Leave"]
    print("PASS")
