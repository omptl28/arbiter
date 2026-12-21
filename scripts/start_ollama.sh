#!/bin/sh
# Start a local Ollama server for Arbiter's local judges (free, runs on this machine only).
# Usage: ./scripts/start_ollama.sh        Stop: ./scripts/stop_ollama.sh
cd "$(dirname "$0")/.." || exit 1
# Use a copy in tools/ollama/ if there is one, else the `ollama` on your PATH.
BIN=./tools/ollama/ollama
[ -x "$BIN" ] || BIN=$(command -v ollama)
if [ -z "$BIN" ]; then
  echo "Ollama isn't installed. Get it from https://ollama.com/download"; exit 1
fi
if curl -s -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
  echo "Ollama is already running."; exit 0
fi
mkdir -p store
# 127.0.0.1 = reachable from this machine only, never from the network.
OLLAMA_HOST=127.0.0.1:11434 nohup "$BIN" serve > store/ollama.log 2>&1 &
echo $! > store/ollama.pid
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -s -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    echo "Ollama started (log: store/ollama.log)."; exit 0
  fi
  sleep 1
done
echo "Ollama didn't start; see store/ollama.log"; exit 1
