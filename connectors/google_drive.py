import os
from pathlib import Path
from functools import partial
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

SKIP = {"archive", "restricted"}
DOC = "application/vnd.google-apps.document"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TYPES = {DOC: "docx", WORD: "docx", "application/pdf": "pdf", "text/plain": "txt"}


def local(root):
    for f in sorted(Path(root).rglob("*")):
        path = f.relative_to(root)
        if f.is_file() and not SKIP.intersection(s.casefold() for s in path.parts):
            stat = f.stat()
            yield (
                str(path),
                str(path),
                f.suffix[1:].lower(),
                f"{stat.st_mtime_ns}-{stat.st_size}",
                f.read_bytes,
            )


def drive():
    creds = Credentials.from_service_account_file(
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"],
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    files = build("drive", "v3", credentials=creds, cache_discovery=False).files()

    def download(fid, mime):
        req = (
            files.export_media(fileId=fid, mimeType=WORD)
            if mime == DOC
            else files.get_media(fileId=fid, supportsAllDrives=True)
        )
        return req.execute(num_retries=3)

    def walk(folder, prefix):
        token = None
        while True:
            page = files.list(
                q=f"'{folder}' in parents and trashed=false",
                pageToken=token,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
                fields="nextPageToken,incompleteSearch,files(id,name,mimeType,version)",
            ).execute(num_retries=3)
            if page.get("incompleteSearch"):
                raise RuntimeError("Incomplete Drive listing")
            for item in page["files"]:
                name, mime, fid = item["name"], item["mimeType"], item["id"]
                path = prefix + name
                if mime == "application/vnd.google-apps.folder":
                    if name.strip().casefold() not in SKIP:
                        yield from walk(fid, path + "/")
                else:
                    yield (
                        fid,
                        path,
                        TYPES.get(mime, ""),
                        item["version"],
                        partial(download, fid, mime),
                    )
            token = page.get("nextPageToken")
            if not token:
                break

    root = os.environ["DRIVE_FOLDER_ID"]
    files.get(fileId=root, supportsAllDrives=True).execute()
    yield from walk(root, "")
