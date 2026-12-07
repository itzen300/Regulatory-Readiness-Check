#!/usr/bin/env sh
# Proves each project rule still fires on a known-bad fixture (guards against silently broken rules).
set -eu
cd "$(dirname "$0")"
out=$(semgrep scan --config dpdpa-platform.yml --metrics=off --quiet --json fixtures)
for id in $(grep -E '^  - id:' dpdpa-platform.yml | awk '{print $3}'); do
  echo "$out" | grep -q "$id" || { echo "RULE DID NOT FIRE: $id"; exit 1; }
done
echo "all project rules fire on fixtures"
