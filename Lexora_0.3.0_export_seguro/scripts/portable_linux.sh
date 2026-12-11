#!/bin/sh
cd "$(dirname "$0")" || exit 1
exec ./Lexora --portable "$@"
