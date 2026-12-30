#!/bin/bash
# blend.sh <scene.py> [name=value ...]
# Runs one scene in Blender without a window. One at a time on this machine: a second one waits for its turn.
L="${TMPDIR:-/tmp}/studio.busy"
until mkdir "$L" 2>/dev/null; do
  P=$(cat "$L/pid" 2>/dev/null)
  if [ -n "$P" ] && ! kill -0 "$P" 2>/dev/null; then rm -rf "$L"; fi
  sleep 0.4
done
echo $$ > "$L/pid"; trap 'rm -rf "$L"' EXIT
S="$1"; shift
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup --python-exit-code 1 -P "$S" -- "$@" 2>&1 \
  | grep -vE '^$|^Blender ([0-9.]+ \(hash|quit$)|^[0-9:.]+ +render +\| Saved: '
exit "${PIPESTATUS[0]}"
