#!/bin/bash
set -eu
resources="$(cd "$(dirname "$0")/../Resources" && pwd -P)"
case "$(uname -m)" in
  arm64) architecture=aarch64 ;;
  x86_64) architecture=x86_64 ;;
  *) exit 1 ;;
esac
exec "$resources/python-$architecture/bin/python3.11" -E -s -B "$resources/launch.py" "$@"
