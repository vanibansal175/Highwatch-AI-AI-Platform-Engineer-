#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-demo}
case "$mode" in
  demo|local|drive|test) ;;
  *) echo 'Usage: bash run.sh [demo|local|drive|test]'; exit 1 ;;
esac
if [[ "$(uname)" == Darwin ]]; then
  if ! command -v brew >/dev/null; then echo 'Install Homebrew from https://brew.sh first.'; exit 1; fi
  command -v python3.12 >/dev/null || brew install python@3.12
  command -v pdftotext >/dev/null || brew install poppler
  command -v tesseract >/dev/null || brew install tesseract
fi
if [[ ! -d .venv ]]; then python3.12 -m venv .venv; fi
source .venv/bin/activate
if ! cmp -s requirements.txt .venv/installed.txt; then
  python -m pip install -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
mkdir -p data
export INDEX_PATH="data/index-$mode.json"
if [[ "$mode" == drive ]]; then
  unset SAMPLE_DIR
  export GOOGLE_APPLICATION_CREDENTIALS="${GOOGLE_APPLICATION_CREDENTIALS:-$HOME/.config/highwatch/credentials.json}"
  test -r "$GOOGLE_APPLICATION_CREDENTIALS" || { echo "Key file missing"; exit 1; }
  python configure.py
else
  export SAMPLE_DIR="${SAMPLE_DIR:-$PWD/nimbus_sample_data/drive_upload}"
  if [[ ! -d "$SAMPLE_DIR" && -d ../nimbus_sample_data/drive_upload ]]; then
    export SAMPLE_DIR="$PWD/../nimbus_sample_data/drive_upload"
  fi
  if [[ ! -d "$SAMPLE_DIR" && -d "$HOME/Downloads/nimbus_sample_data/drive_upload" ]]; then
    export SAMPLE_DIR="$HOME/Downloads/nimbus_sample_data/drive_upload"
  fi
  if [[ ! -d "$SAMPLE_DIR" ]]; then
    for archive in "$HOME"/Downloads/nimbus_sample_data*.zip; do
      if [[ -f "$archive" ]]; then
        python -m zipfile -e "$archive" data/
        export SAMPLE_DIR="$PWD/data/nimbus_sample_data/drive_upload"
        break
      fi
    done
  fi
  if [[ ! -d "$SAMPLE_DIR" ]]; then
    echo "Extract nimbus_sample_data into this folder or set SAMPLE_DIR to drive_upload."; exit 1
  fi
fi
if [[ "$mode" == test ]]; then exec python verify.py "$(dirname "$SAMPLE_DIR")"; fi
if [[ "$mode" == demo ]]; then
  export EMBED_MODEL=hash LLM_MODEL=extract
  echo 'Offline demo: raw passages only'
else
  if ! command -v ollama >/dev/null; then
    if [[ "$(uname)" == Darwin ]]; then brew install ollama; else echo 'Install Ollama first'; exit 1; fi
  fi
  if ! ollama list >/dev/null 2>&1; then
    ollama serve >.venv/ollama.log 2>&1 &
    for i in {1..30}; do if ollama list >/dev/null 2>&1; then break; fi; sleep 1; done
  fi
  export EMBED_MODEL="${EMBED_MODEL:-nomic-embed-text}"
  export LLM_MODEL="${LLM_MODEL:-qwen2.5:1.5b}"
  for model in "$EMBED_MODEL" "$LLM_MODEL"; do ollama show "$model" >/dev/null 2>&1 || ollama pull "$model"; done
fi
echo 'Open http://127.0.0.1:8000/docs and run the sync endpoint before /ask.'
exec python -m uvicorn api.main:app --host 127.0.0.1
