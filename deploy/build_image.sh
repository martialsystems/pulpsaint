#!/usr/bin/env bash
# Build and push the renderer image with no Docker daemon: python:3.12-slim + one layer holding
# numpy, Pillow, fonttools and the pulpsaint wheel (linux/amd64, cp312), pushed with crane.
# usage: deploy/build_image.sh dist/pulpsaint-X.whl registry.cloudflare.com/ACCOUNT/pulpsaint:X
set -euo pipefail
WHEEL=$1; TAG=$2
root=$(mktemp -d); sp=$root/usr/local/lib/python3.12/site-packages; mkdir -p "$sp"
python3 -m pip install --quiet --target "$sp" --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 \
  --python-version 3.12 --implementation cp --only-binary=:all: numpy pillow fonttools
python3 -m pip install --quiet --target "$sp" --no-deps "$WHEEL"
find "$sp" -name __pycache__ -type d -prune -exec rm -rf {} + ; find "$sp" -type d -name tests -prune -exec rm -rf {} +
tar --owner=0 --group=0 --numeric-owner -C "$root" -cf "$root/layer.tar" usr
REG=${TAG%%/*}
(cd "$(dirname "$0")/worker" && npx --yes wrangler containers registries credentials "$REG" --push --pull --json 2>/dev/null) | python3 -c '
import json,sys,subprocess
c=json.load(sys.stdin)
subprocess.run(["crane","auth","login",sys.argv[1],"-u",c["username"],"--password-stdin"],input=c["password"].encode(),check=True,stdout=subprocess.DEVNULL)' "$REG"
crane append --platform linux/amd64 -b python:3.12-slim -f "$root/layer.tar" -t "$TAG"
crane mutate "$TAG" --env PYTHONUNBUFFERED=1 --entrypoint python,-m,pulpsaint,serve,--host,0.0.0.0,--port,8080 -t "$TAG"
rm -rf "$root"
