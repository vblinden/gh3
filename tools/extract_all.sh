#!/bin/sh
# Rebuild disc/ and expanded/ from the ISO: files, scripts as text, symbols.
# Usage: tools/extract_all.sh "path/to/Guitar Hero III.iso"
set -eu
iso=$1
cd "$(dirname "$0")/.."
mkdir -p disc expanded
# 7z warns about data after the end of this image (exit code 1); that is harmless.
7z x -y -odisc "$iso" >/dev/null || [ $? -eq 1 ]
echo "03a6d76d2f6a90869a5f2ae866437155c8ecb430  disc/SLES_549.62" | shasum -c -
python3 tools/extract_wad.py disc/DATAP.HED disc/DATAP.WAD expanded
python3 tools/qb.py names expanded expanded/names.tsv
python3 tools/qb.py all expanded expanded/q
python3 tools/symbols.py dump expanded/localf.bin > expanded/symbols.tsv
python3 tools/symbols.py match expanded/localf.bin disc/SLES_549.62
if command -v llvm-objdump >/dev/null || [ -x /opt/homebrew/opt/llvm/bin/llvm-objdump ]; then
  python3 tools/disasm.py all disc/SLES_549.62 expanded/localf.bin expanded/names.tsv decomp/gh3.s
fi
