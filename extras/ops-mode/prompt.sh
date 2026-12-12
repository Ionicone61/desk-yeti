# Prompt that follows desk-mode: the Deep Space Cyan prompt normally, a Kali-style
# two-line prompt in the ops colour in ops mode (muted red unless desk-mode's ACCENT says
# otherwise). Sourced from ~/.bashrc; checked at every prompt, so open terminals switch too.
__DESK_NORMAL_PS1="\[\e[38;5;39m\][\[\e[38;5;51m\]\u\[\e[38;5;245m\]@\[\e[38;5;45m\]\h \[\e[38;5;153m\]\w\[\e[38;5;39m\]]\[\e[38;5;51m\]⚡ \[\e[0m\]"
__desk_mode_prompt() {
  local d="${XDG_CONFIG_HOME:-$HOME/.config}/desk-mode" m=normal a=d13c44
  [ -r "$d/mode" ] && read -r m < "$d/mode"
  if [ "$m" != ops ]; then PS1="$__DESK_NORMAL_PS1"; return; fi
  [ -r "$d/accent" ] && read -r a < "$d/accent"
  a="${a#\#}"; [[ "$a" =~ ^[0-9a-fA-F]{6}$ ]] || a=d13c44
  local r=$((16#${a:0:2})) g=$((16#${a:2:2})) b=$((16#${a:4:2}))
  local hi="\[\e[1;38;2;$r;$g;${b}m\]"                                   # the ops colour
  local lo="\[\e[0;38;2;$((r*55/100));$((g*55/100));$((b*55/100))m\]"     # its dim frame
  local tx="\[\e[0;38;2;$(((r+2*255)/3));$(((g+2*255)/3));$(((b+2*255)/3))m\]"  # pale path
  PS1="$lo┌──($hi\u㉿\h$lo)-[$tx\w$lo]\n$lo└─$hi\\\$\[\e[0m\] "
}
case ";${PROMPT_COMMAND:-};" in
  *";__desk_mode_prompt;"*) ;;
  *) PROMPT_COMMAND="__desk_mode_prompt${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac
