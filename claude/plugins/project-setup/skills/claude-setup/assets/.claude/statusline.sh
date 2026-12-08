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
# on Windows), so JSON fields are pulled with grep/sed instead. Each field is
# matched by scoping to its enclosing "name": {...} block first, so sibling
# blocks that reuse a field name (e.g. used_percentage in both
# context_window and rate_limits.*) don't collide.

input=$(cat | tr -d '\n')

# Allows one level of nested {..} (e.g. context_window.current_usage) so the
# scan doesn't stop at the nested object's closing brace and truncate the
# outer block before fields like used_percentage are reached.
get_block() {
  printf '%s' "$input" | grep -oE "\"$1\"[[:space:]]*:[[:space:]]*\{[^{}]*(\{[^{}]*\}[^{}]*)*\}" | head -1
}

get_num() {
  printf '%s' "$1" | grep -oE "\"$2\"[[:space:]]*:[[:space:]]*[0-9]+(\.[0-9]+)?" | head -1 | sed -E 's/.*:[[:space:]]*//'
}

get_str() {
  printf '%s' "$1" | grep -oE "\"$2\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" | head -1 | sed -E 's/^"'"$2"'"[[:space:]]*:[[:space:]]*"//; s/"$//'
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
model_block=$(get_block "model")
model_name=$(get_str "$model_block" "display_name")
if [ -n "$model_name" ]; then
  segments+=("${CYAN}${model_name}${RESET}")
fi

# --- 2. Context window usage % (+ token count) -------------------------------
ctx_block=$(get_block "context_window")
ctx_used=$(get_num "$ctx_block" "used_percentage")
# total_input_tokens is the session's cumulative count, not the current context.
# Use current_usage (input + cache creation + cache read) when it is present,
# else used_percentage times the window size.
cur_block=$(get_block "current_usage")
ctx_tokens=""
if [ -n "$cur_block" ]; then
  cu_in=$(get_num "$cur_block" "input_tokens")
  cu_cc=$(get_num "$cur_block" "cache_creation_input_tokens")
  cu_cr=$(get_num "$cur_block" "cache_read_input_tokens")
  if [ -n "$cu_in$cu_cc$cu_cr" ]; then
    ctx_tokens=$(( ${cu_in:-0} + ${cu_cc:-0} + ${cu_cr:-0} ))
  fi
fi
ctx_size=$(get_num "$ctx_block" "context_window_size")
if [ -n "$ctx_used" ]; then
  ctx_color="$GREEN"
  ctx_int=${ctx_used%%.*}
  if [ "$ctx_int" -ge 80 ] 2>/dev/null; then
    ctx_color="$RED"
  elif [ "$ctx_int" -ge 50 ] 2>/dev/null; then
    ctx_color="$YELLOW"
  fi
  ctx_fmt=$(printf '%.0f' "$ctx_used" 2>/dev/null)
  ctx_seg="Ctx ${ctx_fmt}%"
  if [ -z "$ctx_tokens" ] && [ -n "$ctx_size" ]; then
    ctx_tokens=$(awk -v p="$ctx_used" -v s="${ctx_size%%.*}" 'BEGIN { printf "%d", p * s / 100 }')
  fi
  if [ -n "$ctx_tokens" ] && [ -n "$ctx_size" ]; then
    ctx_seg="${ctx_seg} ($((${ctx_tokens%%.*} / 1000))k/$((${ctx_size%%.*} / 1000))k)"
  fi
  segments+=("${ctx_color}${ctx_seg}${RESET}")
fi

# --- 3. Rate-limit usage (5h / 7d) ------------------------------------------
five_block=$(get_block "five_hour")
week_block=$(get_block "seven_day")
five_pct=$(get_num "$five_block" "used_percentage")
week_pct=$(get_num "$week_block" "used_percentage")

rl_color() {
  local pct_int=${1%%.*}
  if [ "$pct_int" -ge 80 ] 2>/dev/null; then
    printf '%s' "$RED"
  elif [ "$pct_int" -ge 50 ] 2>/dev/null; then
    printf '%s' "$YELLOW"
  else
    printf '%s' "$MAGENTA"
  fi
}

rl_parts=()
if [ -n "$five_pct" ]; then
  five_fmt=$(printf '%.0f' "$five_pct" 2>/dev/null)
  rl_parts+=("$(rl_color "$five_pct")5h ${five_fmt}%${RESET}")
fi
if [ -n "$week_pct" ]; then
  week_fmt=$(printf '%.0f' "$week_pct" 2>/dev/null)
  rl_parts+=("$(rl_color "$week_pct")7d ${week_fmt}%${RESET}")
fi
if [ "${#rl_parts[@]}" -gt 0 ]; then
  rl_joined=""
  for i in "${!rl_parts[@]}"; do
    if [ "$i" -eq 0 ]; then
      rl_joined="${rl_parts[$i]}"
    else
      rl_joined="${rl_joined}${DIM}/${RESET}${rl_parts[$i]}"
    fi
  done
  segments+=("$rl_joined")
fi

# --- 4. Output style ----------------------------------------------------------
style_block=$(get_block "output_style")
output_style=$(get_str "$style_block" "name")
if [ -n "$output_style" ]; then
  segments+=("${BLUE}${output_style}${RESET}")
fi

# --- 5. Delivery watcher's last check ---------------------------------------
wake_dir="${CLAUDE_PROJECT_DIR:-$(pwd)}"
wake_file="$wake_dir/.delivery/state/wake-status.txt"
# The 50-character summary delivery_wake.py writes beside the full line (the Watcher pane shows the full one).
wake_short="$wake_dir/.delivery/state/wake-status-short.txt"
[ -f "$wake_short" ] && wake_file="$wake_short"
if [ -f "$wake_file" ]; then
  wake_line=$(head -1 "$wake_file" | cut -c1-60)
  wake_age=$(( $(date +%s) - $(date -r "$wake_file" +%s 2>/dev/null || echo 0) ))
  if [ "$wake_age" -gt 900 ]; then
    segments+=("${RED}watcher stopped $((wake_age / 60))m ago${RESET}")
  elif printf '%s' "$wake_line" | grep -q ' news'; then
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
