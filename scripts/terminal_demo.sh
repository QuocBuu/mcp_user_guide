#!/usr/bin/env bash
# Runs inside GNOME Terminal for the documented screenshots. Commands run against the real server.
set -eu
cd "$NEON_GUIDE_DIR"
clear
case "$1" in
  version)
    printf '$ neon-mcp --version\n'
    neon-mcp --version
    ;;
  session)
    printf '$ python scripts/mcp_call.py session_get_context --fields sdk_version,knowledge_pack,permissions,targets,debug_connected\n'
    python scripts/mcp_call.py session_get_context --fields sdk_version,knowledge_pack,permissions,targets,debug_connected
    ;;
  environment)
    printf '$ python scripts/mcp_call.py dev_check_environment --fields ready_to_build,checks --checks\n'
    python scripts/mcp_call.py dev_check_environment --fields ready_to_build,checks --checks
    ;;
  examples)
    printf '$ python scripts/mcp_call.py sdk_find_examples '\''{"module":"spi"}'\'' --fields count,examples --names\n'
    python scripts/mcp_call.py sdk_find_examples '{"module":"spi"}' --fields count,examples --names
    ;;
  log)
    printf '$ python scripts/mcp_call.py analysis_analyze_log '\''{"text":"[INFO] UART ready\\n[PASS] loopback complete"}'\'' --fields line_count,tags,verdict,problem_lines\n'
    python scripts/mcp_call.py analysis_analyze_log '{"text":"[INFO] UART ready\n[PASS] loopback complete"}' --fields line_count,tags,verdict,problem_lines
    ;;
esac
printf '\n[Command completed. Close this terminal to continue.]\n'
read -r || true
