#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Build native public consumers and test the raw bootstrap in the caller's finite build scope.
set -euo pipefail
export LC_ALL=C

out=${1:?An absolute, absent artifact directory is required}
[[ $out = /* && $# -eq 1 ]]
mkdir -- "$out"
out=$(realpath -e -- "$out")

arch=$(uname -m)
case "$arch" in
    x86_64) machine='Advanced Micro Devices X86-64' ;;
    aarch64) machine='AArch64' ;;
    *) printf 'Unsupported native architecture: %s\n' "$arch" >&2; exit 1 ;;
esac
target="$arch-unknown-linux-gnu"
consumer=tests/linux/ordinary/public_deadline_case.rs
extra_cases=(
    tests/linux/ordinary/public_owner_ended_case.rs
    tests/linux/ordinary/implementation-007/reproduction/ordinary_natural_exit_124.rs
    tests/linux/ordinary/public_exec_refused_case.rs
)
extra_names=(
    ordinary-owner-ended.elf
    ordinary-natural-exit-124.elf
    ordinary-exec-refused.elf
)
cc=$(realpath -e -- "${PTG_ORDINARY_CC:?Set PTG_ORDINARY_CC}")
ar=$(realpath -e -- "${PTG_ORDINARY_AR:?Set PTG_ORDINARY_AR}")
rustc=$(rustup which rustc)
cargo=$(rustup which cargo)
[[ $("$cc" -dumpmachine) = "$arch-linux-gnu" && $("$cc" -dumpfullversion) = 13.3.0 ]]
[[ $("$rustc" --version) = 'rustc 1.88.0 '* ]]
[[ $("$cargo" --version) = 'cargo 1.88.0 '* ]]
ar_version=$("$ar" --version)
[[ $ar_version = 'GNU ar '* ]]
ld=$("$cc" -print-prog-name=ld)
if [[ $ld != /* ]]; then
    ld=$(command -v "$ld")
fi
ld=$(realpath -e -- "$ld")
ld_version=$("$ld" --version)
[[ $ld_version = 'GNU ld '* ]]
cc1=$(realpath -e -- "$("$cc" -print-prog-name=cc1)")
source_commit=$(git rev-parse HEAD)

static_archives=()
for name in libc.a libgcc.a libgcc_eh.a; do
    archive=$("$cc" -static -no-pie -print-file-name="$name")
    [[ $archive = /* && -f $archive ]]
    static_archives+=("$(realpath -e -- "$archive")")
done

rust_flags=(-C target-feature=+crt-static -C relocation-model=static -C embed-bitcode=yes)
release_target="$out/cargo-target"
export CARGO_TARGET_DIR="$release_target" CARGO_PROFILE_RELEASE_LTO=off CARGO_PROFILE_RELEASE_STRIP=none
export RUSTC="$rustc"
if [[ $arch = x86_64 ]]; then
    export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER="$cc"
else
    export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$cc"
fi
export PTG_ORDINARY_CC="$cc" PTG_ORDINARY_AR="$ar"
unset CARGO_ENCODED_RUSTFLAGS
export RUSTFLAGS="${rust_flags[*]}"

"$cargo" build --release --locked --offline --target "$target" --features linux-ordinary-library --lib --bin process-tree-guard --bin ptg --bin process-tree-guard-deadline \
    --message-format=json-render-diagnostics > "$out/CARGO-BUILD.jsonl"
for cli in process-tree-guard ptg process-tree-guard-deadline; do
    binary="$release_target/$target/release/$cli"
    "$binary" --help > "$out/$cli.help"
    grep -Fq -- '--timeout SECONDS -- PROGRAM' "$out/$cli.help"
    code=0
    "$binary" --timeout 0 -- /bin/true 2> "$out/$cli.err" || code=$?
    [[ $code -eq 125 ]]
    grep -Fxq 'PROCESS_GUARD_ERROR: expected a finite timeout in (0, 86400] seconds' "$out/$cli.err"
done
selection=$(jq -ers --arg manifest "$(realpath -e Cargo.toml)" '
    def single($label):
        if length == 1 then .[0] else error("expected exactly one " + $label) end;
    (map(select(.reason == "build-finished")) | single("Cargo completion")) as $finished
    | if $finished.success == true then . else error("Cargo did not report success") end
    | (map(select(.reason == "compiler-artifact" and .manifest_path == $manifest
        and .target.name == "process_tree_guard" and .target.kind == ["lib"]
        and .features == ["linux-ordinary-library"] and .fresh == false))
        | single("ordinary library artifact")) as $library
    | ($library.filenames | map(select(endswith(".rlib"))) | single("ordinary rlib")),
      (map(select(.reason == "build-script-executed" and .package_id == $library.package_id
        and (.cfgs | index("ptg_linux_ordinary_build"))))
        | single("ordinary build-script result") | .out_dir)
' "$out/CARGO-BUILD.jsonl")
mapfile -t selected <<< "$selection"
[[ ${#selected[@]} -eq 2 ]]
rlib=$(realpath -e -- "${selected[0]}")
native=$(realpath -e -- "${selected[1]}")
[[ $rlib = "$release_target/$target/release/"* && -f $rlib ]]
[[ $native = "$release_target/$target/release/build/"*/out && -d $native ]]
[[ -f "$native/libptg_ordinary_caller.a" && -f "$native/ordinary-linux-helper" ]]

# Exercise the exact freestanding object used in the caller and helper.
# No libc or compiler runtime call may leak into this pre-exec entry.
bootstrap="$native/ptg-ordinary-objects/bootstrap_raw.o"
undefined=$(/usr/bin/nm -u -- "$bootstrap")
if [[ -n $undefined ]]; then
    printf 'Unexpected native bootstrap dependencies:\n%s\n' "$undefined" >&2
    exit 1
fi
probe=tests/linux/ordinary/check_native_bootstrap.c
"$cc" -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/linux -Isrc/sys/linux/ordinary \
    "$probe" "$bootstrap" -o "$release_target/check-native-bootstrap"
"$release_target/check-native-bootstrap"

"$cc" -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/linux -Isrc/sys/linux/ordinary \
    tests/linux/ordinary/check_scope.c "$native/libptg_ordinary_caller.a" -o "$release_target/check-scope"
"$release_target/check-scope"

timeout --signal=KILL 20s "$cc" -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/linux -Isrc/sys/linux/ordinary \
    tests/linux/ordinary/check_descriptor_limit.c "$native/libptg_ordinary_caller.a" -o "$release_target/check-descriptor-limit"
timeout --signal=KILL 10s "$release_target/check-descriptor-limit"

timeout --signal=KILL 20s "$cc" -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/linux -Isrc/sys/linux/ordinary \
    tests/linux/ordinary/check_exec_result.c "$native/libptg_ordinary_caller.a" -o "$release_target/check-exec-result"
timeout --signal=KILL 10s "$release_target/check-exec-result"

link_flags=(-C linker="$cc" -C lto=fat -C codegen-units=1 -C opt-level=2 -C panic=abort
    -C link-arg=-static -C link-arg=-no-pie -C link-arg=-Wl,--fatal-warnings -C link-arg=-Wl,--start-group)
for archive in "${static_archives[@]}"; do
    link_flags+=(-C "link-arg=$archive")
done
link_flags+=(-C link-arg=-Wl,--end-group)
link_consumer() {
    "$rustc" --target "$target" "${rust_flags[@]}" --edition=2021 --crate-name ptg_ordinary_downstream \
        --extern "process_tree_guard=$rlib" -L "dependency=$(dirname -- "$rlib")" -L "native=$native" \
        "${link_flags[@]}" "$1" -o "$2"
}
link_consumer "$consumer" "$out/ordinary-fixture.elf"
cp -- "$native/ordinary-linux-helper" "$out/ordinary-linux-helper.elf"

extra_images=()
for index in "${!extra_cases[@]}"; do
    image="$out/${extra_names[index]}"
    link_consumer "${extra_cases[index]}" "$image"
    extra_images+=("$image")
done

for image in "$out/ordinary-fixture.elf" "$out/ordinary-linux-helper.elf" "${extra_images[@]}"; do
    headers=$(/usr/bin/readelf -hW -- "$image")
    grep -Eq '^[[:space:]]*Class:[[:space:]]+ELF64$' <<< "$headers"
    grep -Eq '^[[:space:]]*Data:.*little endian$' <<< "$headers"
    grep -Eq '^[[:space:]]*Type:[[:space:]]+EXEC ' <<< "$headers"
    grep -Eq "^[[:space:]]*Machine:[[:space:]]+$machine$" <<< "$headers"
    segments=$(/usr/bin/readelf -lW -- "$image")
    if grep -Eq '^[[:space:]]*INTERP([[:space:]]|$)' <<< "$segments"; then
        printf 'Unexpected dynamic loader in %s\n' "$image" >&2
        exit 1
    fi
done

{
    printf 'git_commit=%s\n' "$source_commit"
    printf 'target=%s\n' "$target"
    "$rustc" --version --verbose
    "$cargo" --version --verbose
    "$cc" --version
    printf '%s\n' "$ar_version" "$ld_version"
    printf 'cargo_rustflags=%s\n' "$RUSTFLAGS"
    printf 'cargo_release_lto=%s\n' "$CARGO_PROFILE_RELEASE_LTO"
    printf 'cargo_release_strip=%s\n' "$CARGO_PROFILE_RELEASE_STRIP"
    printf 'consumer_rustc_flags='
    printf '%q ' "${rust_flags[@]}" "${link_flags[@]}"
    printf '\n'
    sha256sum -- "$rustc" "$cargo" "$cc" "$cc1" "$ar" "$ld" "${static_archives[@]}" \
        Cargo.toml Cargo.lock build.rs "$consumer" "$probe" "$bootstrap" src/sys/linux/ordinary/caller.c \
        tests/linux/ordinary/check_scope.c src/sys/linux/ordinary/lifecycle.{c,h} \
        tests/linux/ordinary/check_descriptor_limit.c "$release_target/check-descriptor-limit" \
        tests/linux/ordinary/check_exec_result.c "$release_target/check-exec-result" \
        src/sys/linux/ordinary/descriptors.{c,h} src/sys/linux/ordinary/request.c \
        "$release_target/check-scope" "$release_target"/"$target"/release/{process-tree-guard,ptg,process-tree-guard-deadline} \
        "$rlib" "$native/libptg_ordinary_caller.a" "${extra_cases[@]}"
} > "$out/BUILD-RECEIPT.txt"
(
    cd -- "$out"
    sha256sum -- ordinary-fixture.elf ordinary-linux-helper.elf CARGO-BUILD.jsonl BUILD-RECEIPT.txt "${extra_names[@]}" > SHA256SUMS
)
