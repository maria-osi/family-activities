#!/bin/sh
set -eu

chown bot:bot /data
exec setpriv --reuid=bot --regid=bot --init-groups "$@"
