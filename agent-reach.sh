#!/bin/bash
# Agent Reach wrapper script

# Add project venv to PATH
export PATH="/home/jhzhang/projects/novel-spider/.venv/bin:$PATH"

# Run agent-reach with all arguments
exec agent-reach "$@"
