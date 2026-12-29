"""Record real server responses to stdout for manual review."""

import json
import httpx
from pathlib import Path

questions = Path(__file__).with_name("questions.txt").read_text().splitlines()
with httpx.Client(
    base_url="http://127.0.0.1:8000", timeout=240, trust_env=False
) as client:
    for line in questions:
        if line.startswith("- "):
            question = line[2:]
            response = client.post("/ask", json={"query": question})
            print(
                json.dumps(
                    dict(
                        question=question,
                        status=response.status_code,
                        response=response.json(),
                    ),
                    ensure_ascii=False,
                ),
                flush=True,
            )
