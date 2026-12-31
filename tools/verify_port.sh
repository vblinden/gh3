#!/bin/sh
# Blood check and uncached tests, then the web and native builds.
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p tmp
export TMPDIR="$(pwd)/tmp"
python3 tools/build_qb.py >/dev/null
cd port
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
./build-web.sh
if [ "$(uname -s)" = "Darwin" ]; then ./build-native-macos.sh; else ./build-native-linux.sh; fi
echo "verify_port: OK (check + test + web + native)"
