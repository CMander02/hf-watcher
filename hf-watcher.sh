#!/usr/bin/env bash
set -e
cd ~/hf-watcher
exec uv run hf-watcher "$@"
