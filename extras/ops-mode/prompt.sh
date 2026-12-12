# Prompt that follows desk-mode: the Deep Space Cyan prompt normally, a Kali-style
# two-line prompt in muted red in ops mode. Sourced from ~/.bashrc; checked at every prompt,
# so open terminals switch too.
__DESK_NORMAL_PS1="\[\e[38;5;39m\][\[\e[38;5;51m\]\u\[\e[38;5;245m\]@\[\e[38;5;45m\]\h \[\e[38;5;153m\]\w\[\e[38;5;39m\]]\[\e[38;5;51m\]⚡ \[\e[0m\]"
__DESK_OPS_PS1="\[\e[38;5;88m\]┌──(\[\e[1;38;5;167m\]\u㉿\h\[\e[0;38;5;88m\])-[\[\e[0;38;5;181m\]\w\[\e[38;5;88m\]]\n\[\e[38;5;88m\]└─\[\e[1;38;5;167m\]\$\[\e[0m\] "
__desk_mode_prompt() {
  local m=normal
  [ -r "${XDG_CONFIG_HOME:-$HOME/.config}/desk-mode/mode" ] && read -r m < "${XDG_CONFIG_HOME:-$HOME/.config}/desk-mode/mode"
  if [ "$m" = ops ]; then PS1="$__DESK_OPS_PS1"; else PS1="$__DESK_NORMAL_PS1"; fi
}
case ";${PROMPT_COMMAND:-};" in
  *";__desk_mode_prompt;"*) ;;
  *) PROMPT_COMMAND="__desk_mode_prompt${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac
