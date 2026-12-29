"""Prompt once, retaining credentials outside the checkout."""

import json
import os
import re
from pathlib import Path
from dotenv import dotenv_values, set_key

key = Path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"]).expanduser()
print(
    "Share your Drive folder as Viewer with",
    json.loads(key.read_text())["client_email"],
)
existing = os.getenv("DRIVE_FOLDER_ID") or dotenv_values(".env").get(
    "DRIVE_FOLDER_ID", ""
)
if existing and not existing.lower().startswith(("your", "replace", "paste")):
    print("Using configured DRIVE_FOLDER_ID. Edit .env to change it.")
else:
    value = input("Paste Nimbus_RAG_Test folder URL or ID: ").strip()
    fid = value.split("/folders/")[-1].split("?")[0].split("#")[0].rstrip("/")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{10,}", fid):
        raise SystemExit("Expected a Drive folder URL or ID.")
    set_key(".env", "DRIVE_FOLDER_ID", fid)
