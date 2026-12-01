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
version=$("${PYTHON:-python3}" -I -B -c 'import pathlib, sys, tomllib; print(tomllib.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))["package"]["version"])' "$source/Cargo.toml")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+([-+][A-Za-z0-9.+-]+)?$ ]] || { echo "invalid Cargo package version" >&2; exit 1; }
stem="process-tree-guard-$version-separate-service-x86_64-unknown-linux-gnu"
asset="$output/$stem.tar.gz"
[[ ! -e $asset && ! -L $asset ]] || { echo "archive already exists" >&2; exit 1; }

legacy_programs=(process-tree-guard-root process-tree-guard-client)
programs=("${legacy_programs[@]}" process-tree-guard ptg)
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
