# A colorful prompt for the real interactive Bash process used in recordings.
PS1='\[\e[1;32m\]ubuntu@ubuntu\[\e[0m\] \[\e[1;34m\]\W\[\e[0m\] \[\e[1;35m\]❯\[\e[0m\] '
PS2='\[\e[1;35m\]❯\[\e[0m\] '
PROMPT_COMMAND='guide_last_status=$?; printf "%s\n" "$guide_last_status" > "$NEON_GUIDE_SIGNAL"'
