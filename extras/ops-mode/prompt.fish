# fish prompt that follows desk-mode: your own prompt normally, a Kali-style two-line prompt
# in the ops colour in ops mode. Source it at the END of ~/.config/fish/config.fish
# (after anything that sets up your prompt):
#   test -f ~/.config/desk-mode/prompt.fish; and source ~/.config/desk-mode/prompt.fish
# It's checked at every prompt, so open terminals switch too.
if not functions -q __desk_normal_prompt; and functions -q fish_prompt
    functions -c fish_prompt __desk_normal_prompt
end

function fish_prompt
    set -l last $status
    set -l d $HOME/.config/desk-mode
    set -q XDG_CONFIG_HOME; and set d $XDG_CONFIG_HOME/desk-mode
    set -l m normal
    test -r $d/mode; and read m <$d/mode
    if test "$m" != ops
        if functions -q __desk_normal_prompt
            __desk_normal_prompt
        else
            printf '%s> ' (prompt_pwd)
        end
        return
    end
    set -l a d13c44
    test -r $d/accent; and read a <$d/accent
    set a (string replace -r '^#' '' -- $a)
    string match -qr '^[0-9a-fA-F]{6}$' -- $a; or set a d13c44
    set -l r (math "0x"(string sub -s 1 -l 2 $a))
    set -l g (math "0x"(string sub -s 3 -l 2 $a))
    set -l b (math "0x"(string sub -s 5 -l 2 $a))
    set -l lo (printf '%02x%02x%02x' (math -s0 $r \* 0.55) (math -s0 $g \* 0.55) (math -s0 $b \* 0.55))
    set -l tx (printf '%02x%02x%02x' (math -s0 "($r + 510) / 3") (math -s0 "($g + 510) / 3") (math -s0 "($b + 510) / 3"))
    set -l mark '$'
    fish_is_root_user; and set mark '#'
    test $last -ne 0; and set mark "$mark"(set_color normal)(set_color red)" [$last]"
    printf '%s┌──(%s%s㉿%s%s)-[%s%s%s]\n%s└─%s%s%s ' \
        (set_color $lo) (set_color -o $a) $USER (prompt_hostname) (set_color normal; set_color $lo) \
        (set_color $tx) (prompt_pwd) (set_color $lo) \
        (set_color $lo) (set_color -o $a) $mark (set_color normal)
end
