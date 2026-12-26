#!/bin/sh
# Pre-edit hook. config/ is a person's once the ICP is approved; until then (first-time setup) Claude fills it in.
# Edit/Write/MultiEdit: the file_path. Bash: the command, only when it looks like a write under config/.
# ponytail: a heredoc or a Python write slips past; CLAUDE.md says never edit config/ from the shell.
root="${CLAUDE_PROJECT_DIR:-.}"
path=$(python3 -I -c 'import json,sys
try:
    t = json.load(sys.stdin).get("tool_input", {})
    print(t.get("file_path") or t.get("command") or "")
except Exception: print("")')
case "$path" in
  "$root"/config/*|config/*|./config/*) ;;
  *config/*) echo "$path" | grep -Eq '(>|sed +-i|tee |cp |mv |rm |truncate )' || exit 0 ;;
  *) exit 0 ;;
esac
if grep -q '^status: *approved' "$root/config/icp.yaml" 2>/dev/null; then
  echo "config/ is owned by a person once the ICP is approved. Propose the change with the numbers it would move; the owner edits config/icp.yaml. To reopen setup, the owner sets 'status: proposed' by hand." >&2
  exit 2
fi
exit 0
