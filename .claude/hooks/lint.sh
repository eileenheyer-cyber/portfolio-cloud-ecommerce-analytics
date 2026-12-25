#!/bin/bash
# PostToolUse hook: lint the file Claude just edited (Python: ruff, SQL: sqlfluff).
# Exit 2 sends the findings back to Claude; the edit itself is already saved.
export PATH="/opt/homebrew/bin:$PATH"
f=$(jq -r '.tool_input.file_path // .tool_response.filePath // empty')
[ -f "$f" ] || exit 0
cd "$(dirname "$0")/../.." || exit 0

case "$f" in
  *.py)  out=$(ruff check "$f" --output-format concise 2>&1) ;;
  *.sql) out=$(sqlfluff lint "$f" --nocolor 2>&1) ;;
  *)     exit 0 ;;
esac
status=$?

if [ $status -ne 0 ]; then
  { echo "Lint findings in $f:"; echo "$out" | head -60; } >&2
  exit 2
fi
exit 0
