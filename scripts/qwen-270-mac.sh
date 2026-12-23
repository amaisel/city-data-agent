#!/usr/bin/env bash
# Qwen3.5-4B (4-bit, MLX, thinking off) on the 270 templated question groups, one wording
# each: single mode, then agent mode, one run each. Local model, so no API cost.
# Resumable: run the same command again after a stop and it carries on where it left off
# (each graded question is saved as it finishes). Stops on any error.
# Needs on the Mac: Apple Silicon, uv, git that can push to github.com/amaisel/city-data-agent,
# the database at $DATA/nyc.duckdb (by default ~/git/city-data-agent/data), about 3 GB free
# for the model if it isn't cached yet, and the Mac plugged in. It installs the project's
# Python packages, mlx-lm included, into a .venv inside its own worktree.
# Time: about 2.5 hours for single mode and 7 to 8 for agent mode.
# A question whose model call failed is asked again on a rerun. A mode with more than 20
# failed questions stops before its commit; rerun to retry them, or set ALLOW_ERRORS=1 to
# commit anyway (it then applies to both modes in that run). If a stop leaves a result file
# with fewer than 270 records, move it out of its folder and rerun: the rerun rebuilds it from
# the saved questions in seconds.
# Run:  nohup bash ~/qwen-270-mac.sh > ~/qwen-270-mac.out 2>&1 &
set -euo pipefail
MERGED=b125c166471c47ad64e6051e3a2ca97c864c9d6d
MODEL=mlx:mlx-community/Qwen3.5-4B-4bit
REPO=${REPO:-$HOME/git/city-data-agent}
DATA=${DATA:-$REPO/data}
WT=$HOME/git/.worktrees/city-data-agent-qwen-270
BR=checkpoint/qwen-270
R=results/qwen-270
GIT="git -c user.name=amaisel -c user.email=35941902+amaisel@users.noreply.github.com"
die() { echo "STOP: $*" >&2; exit 1; }
push() { for i in 1 2 3 4; do git push -q -u origin "$BR" && return 0; sleep $((i*15)); done; die "push failed"; }
# Replace the home folder in files about to be committed, then refuse if any path is left.
scrub() {
  uv run --no-sync python - "$HOME" "$@" <<'PY'
import sys, pathlib
home, files = sys.argv[1], sys.argv[2:]
for f in files:
    p = pathlib.Path(f)
    p.write_text(p.read_text().replace(home, "~"))
PY
  ! grep -l -e "$HOME" -e "/Users/" "$@" || die "a home path is still in the files above"
}
# Commit and push every finished result file and log not yet committed (safe to repeat).
commit_raw() {
  local files
  files=$(ls "$R"/raw/*.jsonl "$R"/raw/*.log "$R/raw/tables.txt" 2>/dev/null || true)
  [ -n "$files" ] || return 0
  # shellcheck disable=SC2086
  scrub $files
  # shellcheck disable=SC2086
  $GIT add -f $files
  $GIT diff --cached --quiet || $GIT commit -q -m "Qwen3.5-4B: $1 on the 270 template questions

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  push
}
# Check a mode's finished result file before it is committed.
check_mode() {
  local out errs
  out=$(ls "$R"/raw/*-mlx_mlx-community_Qwen3.5-4B-4bit-"$1"-r0.jsonl)
  [ "$(echo "$out" | wc -l | tr -d ' ')" -eq 1 ] || die "expected one $1 result file"
  [ "$(grep -c '"id"' "$out")" -eq 270 ] || die "expected 270 records in $out"
  errs=$(grep -c '"error": true' "$out" || true)
  echo "$1: $(tail -1 "$out")"
  echo "$1 error records: $errs"
  [ "$errs" -le 20 ] || [ "${ALLOW_ERRORS:-0}" = 1 ] \
    || die "$errs failed questions in $1. To retry them, move $WT/$out out of $WT/$R/raw and rerun; to commit anyway, rerun with ALLOW_ERRORS=1"
}
echo "$(date -u +%FT%TZ) start"

# 1. Checks before anything runs.
[ "$(uname -s)/$(uname -m)" = "Darwin/arm64" ] || die "needs an Apple Silicon Mac"
command -v uv >/dev/null || die "uv is not installed"
OTHERS=$(pgrep -fl 'nyc-agent|elms eval|run_variants' | awk -v me=$$ '$1 != me && $0 !~ /qwen-270-mac\.sh/' || true)
[ -z "$OTHERS" ] || die "another eval is running: $OTHERS"
test -s "$DATA/nyc.duckdb" || die "no database at $DATA/nyc.duckdb (set DATA=... to point at it)"

# 2. Its own worktree at the merged code; reused when resuming.
if [ -d "$WT" ]; then
  cd "$WT"
  [ "$(git rev-parse --abbrev-ref HEAD)" = "$BR" ] || die "$WT is not on $BR; look at it by hand"
  git merge-base --is-ancestor "$MERGED" HEAD || die "$WT doesn't contain $MERGED"
  echo "resuming in the existing worktree"
else
  [ -d "$REPO/.git" ] || git clone -q https://github.com/amaisel/city-data-agent "$REPO"
  cd "$REPO"
  git fetch -q origin
  git merge-base --is-ancestor "$MERGED" origin/main || die "$MERGED is not on origin/main"
  ! git ls-remote --exit-code --heads origin "$BR" >/dev/null \
    || die "$BR already exists on origin but $WT is gone. Recreate it with: git worktree prune; git worktree add $WT $BR (after git fetch origin $BR:$BR)"
  ! git show-ref --verify --quiet "refs/heads/$BR" \
    || die "a local branch $BR exists but $WT is gone. Recreate it with: git worktree prune; git worktree add $WT $BR"
  mkdir -p "$(dirname "$WT")"
  git worktree add -q --detach "$WT" "$MERGED"
  cd "$WT"
  git switch -q -c "$BR"
fi
uv sync -q --extra mlx --extra dev > /dev/null 2>&1 || die "uv sync failed"
uv run --no-sync pytest -q > /dev/null || die "tests fail"
uv run --no-sync python -c "import mlx_lm" || die "mlx-lm didn't install"
mkdir -p "$R/raw" "$R/partial"
uv run --no-sync nyc-agent --data "$DATA" tables > "$R/raw/tables.txt"
scrub "$R/raw/tables.txt"

# 3. Single mode, then agent mode. A mode with a finished result file is checked and
#    committed, not run again.
for MODE in single agent; do
  if ls "$R"/raw/*-mlx_mlx-community_Qwen3.5-4B-4bit-"$MODE"-r0.jsonl >/dev/null 2>&1; then
    echo "$MODE already finished"
    check_mode "$MODE"
    commit_raw "$MODE mode"
    continue
  fi
  echo "$(date -u +%FT%TZ) $MODE"
  caffeinate -dimsu uv run --no-sync nyc-agent --data "$DATA" --memory-limit 2GB eval run \
    --model "$MODEL" --mode "$MODE" --questions evals/templates.toml --phrasings 1 \
    --checkpoint "$R/partial/$MODE.jsonl" --out "$R/raw" 2>&1 | tee -a "$R/raw/$MODE.log"
  check_mode "$MODE"
  commit_raw "$MODE mode"
done
commit_raw "results"
echo "$(date -u +%FT%TZ) DONE"
