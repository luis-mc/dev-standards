# Entry of every luismc-delivery hook (DL-140). hooks.json sources it:
#   . "${CLAUDE_PLUGIN_ROOT}/hooks/entry.sh" <script in scripts/> [args]
# Until python starts it uses bash builtins only (no fork, no pipe, no grep):
#   1. A project that did not opt in pays near zero: walk up from the working folder (and from
#      CLAUDE_PROJECT_DIR) for a .delivery folder. A .git FILE (a worktree) is not a stop: its main checkout may hold
#      .delivery, and only python can resolve that (DL90), so the walk hands over to python.
#   2. Pick the interpreter with `hash` and BASH_CMDS: python3, unless it is the Windows Store stub, else python.
# A path with a backslash cannot be walked here, so python decides (fail open).
_dl_opted_in() {
  local d n
  for d in "$PWD" "${CLAUDE_PROJECT_DIR:-}"; do
    [ -n "$d" ] || continue
    case $d in *\\*) return 0 ;; esac
    while :; do
      [ -d "$d/.delivery" ] && return 0
      [ -f "$d/.git" ] && return 0
      [ -z "$d" ] && break
      n=${d%/*}
      [ "$n" = "$d" ] && break
      d=$n
    done
  done
  return 1
}
if [ "${DELIVERY_ENTRY_FORCE:-}" != 1 ] && ! _dl_opted_in; then
  unset -f _dl_opted_in
  exit 0
fi
unset -f _dl_opted_in
# 3. DELIVERY_STDIN_RE (an ERE, set by hooks.json for a recorder that acts on a few commands): read the hook input with
#    builtins and stop when it does not match, so the call starts no python at all.
_dl_in=
if [ -n "${DELIVERY_STDIN_RE:-}" ]; then
  IFS= read -r -d '' _dl_in
  [[ $_dl_in =~ $DELIVERY_STDIN_RE ]] || exit 0
fi
hash python3 2>/dev/null
_dl_py=${BASH_CMDS[python3]:-}
case $_dl_py in '' | *WindowsApps*) _dl_py=python ;; esac
_dl_script=$1
shift
if [ -n "${DELIVERY_STDIN_RE:-}" ]; then
  exec "$_dl_py" "${CLAUDE_PLUGIN_ROOT}/scripts/$_dl_script" "$@" <<<"$_dl_in"
fi
exec "$_dl_py" "${CLAUDE_PLUGIN_ROOT}/scripts/$_dl_script" "$@"
