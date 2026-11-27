# Guide instructions

- Keep the user-facing guide in English, concise, and organized by task. Label terminal commands separately from prompts to an AI client.
- Show commands in a readable shell-styled block with an accessible copy button. Break long shell commands with `\` continuations rather than allowing horizontal scrolling when practical; copied commands must remain valid.
- Demonstrate the installation and other important steps with GIFs of commands actually typed and executed in a real Ubuntu terminal. Use a clear, colorful prompt and genuine output; never present fabricated output as an execution. Use temporary workspaces for examples and explain when demonstration paths differ from the guide.
- Keep terminal recordings tightly framed around the command and output. Avoid excessive blank space, make the text readable, and provide a still-image fallback for reduced-motion users. Do not claim physical-board results unless verified on a real board.
- Preserve numbered red or yellow notices for important risks and prerequisites, but keep them short and specific.
- Run `python3 scripts/validate_guide.py`, check changed scripts, and verify relevant UI interactions before publishing. Confirm the GitHub Pages workflow succeeds after a requested push.
