#!/usr/bin/env bash
set -euo pipefail

site_dir=$(cd "$(dirname "$0")/.." && pwd)
built_site=${SIEVARY_QA_DIST:-$site_dir/dist}

if [[ $# == 2 && $1 == static ]]; then
    "$site_dir/../../.venv/bin/python" "$site_dir/scripts/check-links.py" "$built_site"
    mapfile -d '' pages < <(find "$built_site" -type f -name '*.html' -print0 | sort -z)
    exec java -Xmx512m -jar "$2" --format json --filterpattern '^CSS:.*' "${pages[@]}"
fi
if [[ $# == 3 && $1 == browser ]]; then
    exec "$site_dir/../../.venv/bin/python" "$site_dir/qa/serve.py" "$built_site" "$2" "$3"
fi
printf 'Usage: %s static VNU_JAR | browser AXE_JS RESULT_JSONL\n' "$0" >&2
exit 2
