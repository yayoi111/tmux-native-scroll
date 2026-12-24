#!/bin/sh
set -eu
plugin_dir=$(CDPATH='' cd "$(dirname "$0")" && pwd)
exec python3 -I "$plugin_dir/scripts/install.py"
