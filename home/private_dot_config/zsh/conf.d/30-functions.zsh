if command -v yazi >/dev/null 2>&1; then
  y() {
    local tmp cwd
    tmp="$(mktemp "${TMPDIR:-/tmp}/yazi-cwd.XXXXXX")" || return
    command yazi "$@" --cwd-file="$tmp"
    if cwd="$(command cat -- "$tmp" 2>/dev/null)" && [[ -n "$cwd" && "$cwd" != "$PWD" ]]; then
      builtin cd -- "$cwd"
    fi
    command rm -f -- "$tmp"
  }
  alias yy='y'
  alias r='y'
  alias ranger='y'
fi

# cct [name] [claude args...]: start Claude Code in a throwaway project under
# ~/workspace/scratch, so ad-hoc sessions never run from $HOME. A fixed path
# per name keeps `claude --resume` working; omit the name for a timestamp.
cct() {
  local name="${1:-$(date +%Y%m%d-%H%M)}"
  (( $# )) && shift
  if [[ "$name" == */* || "$name" == .* ]]; then
    print -u2 "cct: name must be a plain directory name"
    return 1
  fi
  local dir="$HOME/workspace/scratch/$name"
  mkdir -p -- "$dir" && builtin cd -- "$dir" && command claude "$@"
}

# cxt [name] [codex args...]: like cct, with a fixed path per name for
# `codex resume`; omit the name for a timestamp.
cxt() {
  local name="${1:-$(date +%Y%m%d-%H%M)}"
  (( $# )) && shift
  if [[ "$name" == */* || "$name" == .* ]]; then
    print -u2 "cxt: name must be a plain directory name"
    return 1
  fi
  local dir="$HOME/workspace/scratch/$name"
  mkdir -p -- "$dir" && builtin cd -- "$dir" && command codex "$@"
}

if [[ $OSTYPE == linux* && -o interactive ]] && (( $+functions[detect-clipboard] )) && ! detect-clipboard; then
  clipcopy() (
    if detect-clipboard; then
      clipcopy "$@"
      return
    fi

    if ! zmodload zsh/terminfo 2>/dev/null || [[ -z ${terminfo[Ms]-} ]]; then
      print -u2 'clipcopy: no clipboard backend or OSC 52 terminal capability'
      return 1
    fi

    # Open the controlling terminal separately from piped input or prompt output.
    local encoded
    {
      encoded=$(command base64 -w 0 < "${1:-/dev/stdin}") || return
      printf '\033]52;c;%s\007' "$encoded"
    } > /dev/tty
  )

  # Oh My Zsh's paste detection redefines both functions. Keep it in a subshell.
  clippaste() ( detect-clipboard; clippaste "$@" )
fi

# Oh My Zsh's copypath uses print -n, which interprets backslashes in paths.
if [[ $OSTYPE == linux* ]] && (( $+functions[copypath] )); then
  copypath() {
    local file="${1:-.}"
    file="${file:a}"
    print -rn -- "$file" | clipcopy || return 1
    print -r -- "${(%):-%B}${file}${(%):-%b} copied to clipboard."
  }
fi
