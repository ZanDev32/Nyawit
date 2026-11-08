#!/bin/bash
# Verify a locale has exactly the same key tree as en.json.
set -euo pipefail
file="${1:?usage: check_translations.sh <locale.json>}"
ref="$(dirname "$0")/../dashboard/public/locales/en.json"
python3 - "$ref" "$file" <<'PY'
import json, sys

def keys(path):
    out = set()
    def walk(node, prefix=""):
        for key, value in node.items():
            full = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                walk(value, full)
            else:
                out.add(full)
    walk(json.load(open(path)))
    return out

reference = keys(sys.argv[1])
current = keys(sys.argv[2])
missing = sorted(reference - current)
extra = sorted(current - reference)
for key in missing:
    print(f"translation lacks {key}")
for key in extra:
    print(f"found extra key {key}")
if missing or extra:
    print(f"Check failed. missing keys: {len(missing)}, extra keys: {len(extra)}")
    sys.exit(1)
print("Check passed. No extra/missing keys.")
PY
