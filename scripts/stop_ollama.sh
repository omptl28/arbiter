#!/bin/sh
# Stop the Ollama server that start_ollama.sh started (frees the memory the model uses).
cd "$(dirname "$0")/.." || exit 1
PID=$(cat store/ollama.pid 2>/dev/null)
if [ -n "$PID" ] && ps -p "$PID" -o command= 2>/dev/null | grep -q "ollama"; then
  kill "$PID" && echo "Ollama stopped."
else
  echo "No Ollama server started by start_ollama.sh is running."
fi
rm -f store/ollama.pid
