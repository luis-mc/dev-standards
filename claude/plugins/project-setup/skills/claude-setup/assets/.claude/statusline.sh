#!/usr/bin/env bash
# Claude Code statusLine script
# Reads statusline JSON from stdin and prints a single colored status line.
#
# Segments (in order):
#   1. Model name                        - cyan
#   2. Context window usage % (+ tokens) - traffic-light (green/yellow/red)
#   3. Rate-limit usage (5h/7d)          - magenta, traffic-light per window if possible
#   4. Output style name                 - blue
#   5. Delivery watcher's last check     - green "ok", yellow on news, red when
#      stale (from .delivery/state/wake-status.txt, written by delivery_wake.py
#      with no model, so it costs no tokens)
#
# Segments are separated with a dim " | ". Any segment whose data is not
# present in the input JSON is silently omitted so the line never breaks.
#
# No jq dependency: jq is not guaranteed to be on PATH (e.g. plain git-bash
# on Windows), so JSON fields are pulled with bash's own regex matching. It starts
# no subprocess for them: each process costs about 30 ms on Windows. Each field is
# matched by scoping to its enclosing "name": {...} block first, so sibling
# blocks that reuse a field name (e.g. used_percentage in both
# context_window and rate_limits.*) don't collide.

# Read stdin once, without a subprocess, and drop the newlines.
input=$(</dev/stdin)
input=${input//$'\n'/}
input=${input//$'\r'/}

# Every helper sets a variable (REPLY) and starts no process: a render used to
# start about 60 (grep, head, sed per field), which cost 1.9 s on Windows.
# get_block NAME: the text of the first "NAME": {...} block in the input,
# allowing one level of nested {..} (e.g. context_window.current_usage).
get_block() {
  REPLY=""
  local re="\"$1\"[[:space:]]*:[[:space:]]*(\{[^{}]*(\{[^{}]*\}[^{}]*)*\})"
  if [[ $input =~ $re ]]; then REPLY=${BASH_REMATCH[1]}; fi
}

# get_num TEXT NAME: the first number for "NAME" in TEXT.
get_num() {
  REPLY=""
  local re="\"$2\"[[:space:]]*:[[:space:]]*([0-9]+(\.[0-9]+)?)"
  if [[ $1 =~ $re ]]; then REPLY=${BASH_REMATCH[1]}; fi
}

# get_str TEXT NAME: the first string value for "NAME" in TEXT.
get_str() {
  REPLY=""
  local re="\"$2\"[[:space:]]*:[[:space:]]*\"([^\"]*)\""
  if [[ $1 =~ $re ]]; then REPLY=${BASH_REMATCH[1]}; fi
}

# round_pct VALUE: VALUE rounded to a whole number, in pure bash (no printf fork).
round_pct() {
  local v=$1 whole=${1%%.*} frac=""
  [[ $v == *.* ]] && frac=${v#*.}
  REPLY=$((10#${whole:-0}))
  [[ -n $frac && ${frac:0:1} -ge 5 ]] && REPLY=$((REPLY + 1))
  return 0
}

# --- ANSI color helpers -----------------------------------------------------
RESET=$'\033[0m'
DIM=$'\033[2m'
CYAN=$'\033[36m'
BLUE=$'\033[34m'
GREEN=$'\033[32m'
YELLOW=$'\033[33m'
RED=$'\033[31m'
MAGENTA=$'\033[35m'

SEP="${DIM} | ${RESET}"

segments=()

# --- 1. Model name -----------------------------------------------------------
get_block "model"; get_str "$REPLY" "display_name"
model_name=$REPLY
if [ -n "$model_name" ]; then
  segments+=("${CYAN}${model_name}${RESET}")
fi

# --- 2. Context window usage % (+ token count) -------------------------------
get_block "context_window"; ctx_block=$REPLY
get_num "$ctx_block" "used_percentage"; ctx_used=$REPLY
# total_input_tokens is the session's cumulative count, not the current context.
# Use current_usage (input + cache creation + cache read) when it is present,
# else used_percentage times the window size.
get_block "current_usage"; cur_block=$REPLY
ctx_tokens=""
if [ -n "$cur_block" ]; then
  get_num "$cur_block" "input_tokens"; cu_in=$REPLY
  get_num "$cur_block" "cache_creation_input_tokens"; cu_cc=$REPLY
  get_num "$cur_block" "cache_read_input_tokens"; cu_cr=$REPLY
  if [ -n "$cu_in$cu_cc$cu_cr" ]; then
    ctx_tokens=$(( ${cu_in:-0} + ${cu_cc:-0} + ${cu_cr:-0} ))
  fi
fi
get_num "$ctx_block" "context_window_size"; ctx_size=$REPLY
if [ -n "$ctx_used" ]; then
  ctx_color="$GREEN"
  ctx_int=${ctx_used%%.*}
  if [ "$ctx_int" -ge 80 ] 2>/dev/null; then
    ctx_color="$RED"
  elif [ "$ctx_int" -ge 50 ] 2>/dev/null; then
    ctx_color="$YELLOW"
  fi
  round_pct "$ctx_used"; ctx_fmt=$REPLY
  ctx_seg="Ctx ${ctx_fmt}%"
  if [ -z "$ctx_tokens" ] && [ -n "$ctx_size" ]; then
    ctx_tokens=$(( ctx_int * ${ctx_size%%.*} / 100 ))
  fi
  if [ -n "$ctx_tokens" ] && [ -n "$ctx_size" ]; then
    ctx_seg="${ctx_seg} ($((${ctx_tokens%%.*} / 1000))k/$((${ctx_size%%.*} / 1000))k)"
  fi
  segments+=("${ctx_color}${ctx_seg}${RESET}")
fi

# --- 3. Rate-limit usage (5h / 7d) ------------------------------------------
get_block "five_hour"; get_num "$REPLY" "used_percentage"; five_pct=$REPLY
get_block "seven_day"; get_num "$REPLY" "used_percentage"; week_pct=$REPLY

# rl_color PCT: sets REPLY to the color for that percentage.
rl_color() {
  local pct_int=${1%%.*}
  if [ "$pct_int" -ge 80 ] 2>/dev/null; then
    REPLY=$RED
  elif [ "$pct_int" -ge 50 ] 2>/dev/null; then
    REPLY=$YELLOW
  else
    REPLY=$MAGENTA
  fi
}

rl_joined=""
if [ -n "$five_pct" ]; then
  round_pct "$five_pct"; five_fmt=$REPLY
  rl_color "$five_pct"
  rl_joined="${REPLY}5h ${five_fmt}%${RESET}"
fi
if [ -n "$week_pct" ]; then
  round_pct "$week_pct"; week_fmt=$REPLY
  rl_color "$week_pct"
  [ -n "$rl_joined" ] && rl_joined="${rl_joined}${DIM}/${RESET}"
  rl_joined="${rl_joined}${REPLY}7d ${week_fmt}%${RESET}"
fi
if [ -n "$rl_joined" ]; then
  segments+=("$rl_joined")
fi

# --- 4. Output style ----------------------------------------------------------
get_block "output_style"; get_str "$REPLY" "name"
output_style=$REPLY
if [ -n "$output_style" ]; then
  segments+=("${BLUE}${output_style}${RESET}")
fi

# --- 5. Delivery watcher's last check ---------------------------------------
wake_dir="${CLAUDE_PROJECT_DIR:-$PWD}"
wake_file="$wake_dir/.delivery/state/wake-status.txt"
# The 50-character summary delivery_wake.py writes beside the full line (the Watcher pane shows the full one).
wake_short="$wake_dir/.delivery/state/wake-status-short.txt"
[ -f "$wake_short" ] && wake_file="$wake_short"
if [ -f "$wake_file" ]; then
  wake_line=""
  IFS= read -r wake_line < "$wake_file" || true
  wake_line=${wake_line%$'\r'}
  wake_line=${wake_line:0:60}
  # One `date` call for the file's age; `printf %T` gives "now" with no process.
  wake_mtime=$(date -r "$wake_file" +%s 2>/dev/null || echo 0)
  printf -v wake_now '%(%s)T' -1
  wake_age=$(( wake_now - wake_mtime ))
  if [ "$wake_age" -gt 900 ]; then
    segments+=("${RED}watcher stopped $((wake_age / 60))m ago${RESET}")
  elif [[ $wake_line == *' news'* ]]; then
    segments+=("${YELLOW}${wake_line}${RESET}")
  else
    segments+=("${GREEN}${wake_line}${RESET}")
  fi
fi

# --- Join segments with dim separator ----------------------------------------
line=""
for i in "${!segments[@]}"; do
  if [ "$i" -eq 0 ]; then
    line="${segments[$i]}"
  else
    line="${line}${SEP}${segments[$i]}"
  fi
done

printf '%s' "$line"
