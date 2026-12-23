#!/bin/sh
set -eu
plugin_dir=$(CDPATH='' cd "$(dirname "$0")" && pwd)
exec tmux source-file "$plugin_dir/scroll.conf"
