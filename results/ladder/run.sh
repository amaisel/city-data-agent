#!/usr/bin/env bash
# Ladder of city-data-agent eval runs on API models (approved 2026-12-19, ~$35 budget).
# One run at a time: token counts come from `llm logs -n 1`, so runs must not overlap.
# This script uses its own llm log database (LLM_USER_PATH) so other llm users on the
# VM can't be mistaken for these calls. Each run sits under a 1.5 GB memory cap.
# After each run the results are committed and pushed to checkpoint/ladder-runs.
# Stops before a step if the summed cost passes $45.
set -u
cd "$(dirname "$0")/../.."
export LLM_USER_PATH="$HOME/.cache/llm-ladder"
export XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
OUT=results/ladder
Q=evals/templates.toml
AGENT="$PWD/.venv/bin/nyc-agent"
LIMIT=45
MODELS="oss luna terra sol"

spent() {
  python3 - "$OUT" <<'EOF'
import glob, json, sys
total = 0.0
for f in glob.glob(f"{sys.argv[1]}/*.jsonl"):
    for line in open(f):
        try:
            s = json.loads(line).get("summary")
        except json.JSONDecodeError:
            continue
        if s and s.get("cost_usd"):
            total += s["cost_usd"]
print(f"{total:.4f}")
EOF
}

save() {
  git add -f "$OUT"
  git commit -q -m "Ladder: $1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" || true
  for i in 1 2 3 4; do git push -q origin HEAD:checkpoint/ladder-runs && break; sleep $((i * 15)); done
}

over_budget() {
  local s; s=$(spent)
  echo "$(date -u +%FT%TZ) spent so far: \$$s"
  python3 -c "import sys; sys.exit(0 if float('$s') > $LIMIT else 1)"
}

run() {  # label, then eval run args
  local label=$1; shift
  echo "$(date -u +%FT%TZ) START $label"
  systemd-run --user --scope -q -p MemoryMax=1500M -p MemorySwapMax=200M -- \
    "$AGENT" eval run --questions "$Q" --out "$OUT" "$@"
  echo "$(date -u +%FT%TZ) END $label rc=$?"
  save "$label"
}

step() {  # name, then args shared by the four models
  local name=$1; shift
  if over_budget; then echo "Over \$$LIMIT before step $name; stopping."; save "stopped over budget before $name"; exit 1; fi
  for m in $MODELS; do run "$name $m" --model "llm:$m" "$@"; done
}

step "a single p1" --mode single --phrasings 1
step "b agent p1" --mode agent --phrasings 1
step "c single p1 repeats2" --mode single --phrasings 1 --repeats 2
step "d single all-wordings sample90" --mode single --sample 90 --seed 0

over_budget || true
.venv/bin/nyc-agent eval stats --compare $OUT/*llm_*.jsonl > $OUT/stats.md
.venv/bin/nyc-agent eval stats --compare $OUT/*llm_*.jsonl --by level > $OUT/stats-by-level.md
save "stats"
echo "$(date -u +%FT%TZ) DONE"
