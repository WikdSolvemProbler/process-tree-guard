#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Assemble the same-run separate-service binaries and inactive deployment files.
set -euo pipefail
export LC_ALL=C

if [[ $# != 3 ]]; then
    echo "usage: $0 SOURCE RAW_ARTIFACT OUTPUT_DIRECTORY" >&2
    exit 2
fi
source=$(cd -- "$1" && pwd -P)
raw=$(cd -- "$2" && pwd -P)
output=$(cd -- "$3" && pwd -P)
legacy_programs=(process-tree-guard-root process-tree-guard-client)
programs=("${legacy_programs[@]}" process-tree-guard ptg)
metadata=$("${PYTHON:-python3}" -I -B - "$source/Cargo.toml" "$raw" "${programs[@]}" <<'PY'
from pathlib import Path
import re
import sys
import tomllib

machines = {62: "x86_64", 183: "aarch64"}
architectures = set()
for name in sys.argv[3:]:
    with (Path(sys.argv[2]) / name).open("rb") as image:
        header = image.read(64)
    if (len(header) != 64 or header[:7] != b"\x7fELF\x02\x01\x01"
            or header[7] not in (0, 3) or int.from_bytes(header[16:18], "little") not in (2, 3)):
        sys.exit(f"{name}: expected a little-endian Linux ELF64 executable")
    machine = int.from_bytes(header[18:20], "little")
    if machine not in machines:
        sys.exit(f"{name}: unsupported ELF machine {machine}")
    architectures.add(machines[machine])
if len(architectures) != 1:
    sys.exit("Linux executables have different architectures")
with Path(sys.argv[1]).open("rb") as manifest:
    version = tomllib.load(manifest)["package"]["version"]
if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.+-]+)?", version):
    sys.exit("invalid Cargo package version")
print(version, architectures.pop())
PY
)
read -r version architecture <<< "$metadata"
stem="process-tree-guard-$version-separate-service-$architecture-unknown-linux-gnu"
asset="$output/$stem.tar.gz"
[[ ! -e $asset && ! -L $asset ]] || { echo "archive already exists" >&2; exit 1; }

templates=(50-process-tree-guard-ref.rules.in process-tree-guard.socket process-tree-guard@.service README.md)
scratch=$(mktemp -d "$output/.ptg-linux-package.XXXXXX")
# The owned temporary directory is a verified child of the output directory.
[[ $scratch == "$output"/.ptg-linux-package.* && -d $scratch && ! -L $scratch ]]
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p -- "$scratch/$stem/deployment"
for program in "${programs[@]}"; do
    install -m 0755 -- "$raw/$program" "$scratch/$stem/$program"
done
# Check both exact manifests against the staged bytes and CI's filename order.
verify_manifest() {
    local manifest=$1
    shift
    (cd -- "$scratch/$stem" && sha256sum --binary -- "$@") |
        sed 's/ \*/  /' | cmp -- "$raw/$manifest" -
}
verify_manifest SHA256SUMS "${legacy_programs[@]}"
verify_manifest SHA256SUMS.separate-service "${programs[@]}"

for template in "${templates[@]}"; do
    install -m 0644 -- "$source/src/sys/linux/deployment/$template" "$scratch/$stem/deployment/$template"
done
install -m 0644 -- "$source/LICENSE" "$source/NOTICE" "$scratch/$stem/"
documents=(LICENSE NOTICE "${templates[@]/#/deployment/}")
(cd -- "$scratch/$stem" && sha256sum --binary -- "${programs[@]}" "${documents[@]}" > SHA256SUMS)

# Declare modes independently of the staging filesystem. Member order and
# metadata are fixed, and gzip stores no timestamp or original filename.
tar_options=(--format=ustar --mtime=@0 --owner=0 --group=0 --numeric-owner -C "$scratch")
tar "${tar_options[@]}" --no-recursion --mode=0755 -cf "$scratch/archive.tar" -- \
    "$stem" "$stem/deployment" "${programs[@]/#/$stem/}"
tar "${tar_options[@]}" --mode=0644 -rf "$scratch/archive.tar" -- \
    "${documents[@]/#/$stem/}" "$stem/SHA256SUMS"
gzip -n -c -- "$scratch/archive.tar" > "$scratch/$stem.tar.gz"
ln -- "$scratch/$stem.tar.gz" "$asset"
