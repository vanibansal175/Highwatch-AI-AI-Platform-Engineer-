import json
import os
from pathlib import Path
from threading import Lock
import faiss
import numpy as np

from embedding.model import MODEL, encode
from processing.parser import extract
from processing.chunker import chunks

DB = Path(os.getenv("INDEX_PATH", ".index.json"))

lock = Lock()
UNKNOWN = {"answer": "I could not find that in the available documents.", "sources": []}


class Snapshot:
    def __init__(self, docs):
        self.docs = docs
        self.rows = [(d, c) for d in docs.values() for c in d["chunks"]]
        if self.rows:
            vectors = np.array([c["embedding"] for d, c in self.rows], dtype="float32")
            self.index = faiss.IndexFlatIP(vectors.shape[1])
            self.index.add(vectors)


def load():
    data = json.loads(DB.read_text()) if DB.exists() else {}
    return Snapshot(data.get("docs", {}) if data.get("model") == MODEL else {})


current = load()


def sync(items, source):
    global current
    with lock:
        old = current.docs
        docs, skipped, pending = {}, [], []
        reused = 0
        for fid, path, kind, version, fetch in items:
            if kind not in ("txt", "pdf", "docx"):
                skipped.append([path, "unsupported"])
                continue
            prev = old.get(fid, {})
            if (
                prev.get("source") == source
                and prev.get("version") == version
                and prev["path"] == path
            ):
                docs[fid] = prev
                reused += 1
                continue
            data = fetch()
            try:
                parts = list(chunks(extract(data, kind)))
            except FileNotFoundError:
                raise
            except Exception as exc:
                skipped.append([path, "parse error or locked: " + type(exc).__name__])
                continue
            if not parts:
                skipped.append([path, "empty"])
                continue
            name = path.split("/")[-1]
            docs[fid] = dict(
                doc_id=fid,
                file_name=name,
                path=path,
                source=source,
                version=version,
                chunks=[],
            )
            for part in parts:
                chunk = {"chunk_text": part}
                docs[fid]["chunks"].append(chunk)
                pending.append((name.replace("_", " ") + "\n" + part, chunk))
        if pending:
            vectors = encode([t for t, c in pending])
            for (_, chunk), vector in zip(pending, vectors, strict=True):
                chunk["embedding"] = vector.tolist()
        snapshot = Snapshot(docs)
        tmp = DB.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(model=MODEL, docs=docs)))
        tmp.replace(DB)
        current = snapshot

        return dict(
            indexed=len(docs),
            reused=reused,
            removed=len(old.keys() - docs.keys()),
            chunks=len(snapshot.rows),
            skipped=skipped,
        )
