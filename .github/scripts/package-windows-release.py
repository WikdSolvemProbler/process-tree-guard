#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
"""Stage installer-compatible Windows ZIPs and optional same-run Linux archives."""

import argparse
from hashlib import sha256
from os.path import lexists
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


TARGETS = {
    "x86_64-pc-windows-msvc": 0x8664,
    "aarch64-pc-windows-msvc": 0xAA64,
}
PROGRAMS = (
    "process-tree-guard.exe",
    "process-tree-guard-deadline.exe",
    "process-tree-guard-gate.exe",
    "process-tree-guard-contain.exe",
    "ptg.exe",
)
DOCUMENTS = ("LICENSE", "NOTICE", "POLICY.md", "README.md")


def parse_version(source):
    with (source / "Cargo.toml").open("rb") as manifest:
        version = tomllib.load(manifest)["package"]["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", version):
        raise ValueError("invalid release version in Cargo.toml")
    return version


def check_pe(data, machine, name):
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"{name} is missing a DOS header")
    offset = struct.unpack_from("<I", data, 0x3C)[0]
    if offset < 64 or offset + 26 > len(data) or data[offset:offset + 4] != b"PE\x00\x00":
        raise ValueError(f"{name} is missing a PE header")
    actual_machine = struct.unpack_from("<H", data, offset + 4)[0]
    optional_size, characteristics, magic = struct.unpack_from("<HHH", data, offset + 20)
    if (actual_machine != machine or optional_size < 2
            or offset + 24 + optional_size > len(data) or magic != 0x20B
            or characteristics & 0x2002 != 0x0002):
        raise ValueError(f"{name} is not a matching 64-bit PE executable")


def checksums(files):
    return "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items()).encode("ascii")


def build(source, artifacts, output, linux_artifact=None, linux_ordinary_artifact=None):
    if lexists(output):
        raise FileExistsError(f"the output path already exists: {output}")
    version = parse_version(source)
    linux_assets = {}
    for flavor, folder in (("separate-service", linux_artifact), ("ordinary", linux_ordinary_artifact)):
        if folder is not None:
            name = f"process-tree-guard-{version}-{flavor}-x86_64-unknown-linux-gnu.tar.gz"
            linux_assets[name] = (folder / name).read_bytes()
    documents = {name: (source / name).read_bytes() for name in DOCUMENTS}
    packages = {}
    for target, machine in TARGETS.items():
        folder = artifacts / f"process-tree-guard-{target}"
        if {path.name for path in folder.iterdir()} != set(PROGRAMS):
            raise ValueError(f"unexpected CI artifact contents for {target}")
        payload = {}
        for name in PROGRAMS:
            image = (folder / name).read_bytes()
            check_pe(image, machine, f"{target}/{name}")
            payload[name] = image
        packages[f"process-tree-guard-{version}-{target}"] = payload | documents

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".ptg-release-", dir=output.parent) as temporary:
        stage = Path(temporary) / "assets"
        stage.mkdir()
        archives = {}
        for stem, payload in packages.items():
            path = stage / f"{stem}.zip"
            files = payload | {"SHA256SUMS": checksums(payload)}
            with ZipFile(path, "x") as archive:
                for name, data in files.items():
                    entry = ZipInfo(f"{stem}/{name}", (1980, 1, 1, 0, 0, 0))
                    entry.create_system = 3
                    entry.external_attr = 0o100644 << 16
                    archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
            archives[path.name] = path.read_bytes()
        release_files = archives | {
            f"{stem}/{name}": data for stem, payload in packages.items()
            for name, data in payload.items()
        }
        for name, data in linux_assets.items():
            (stage / name).write_bytes(data)
            release_files[name] = data
        (stage / "SHA256SUMS").write_bytes(checksums(release_files))
        if lexists(output):
            raise FileExistsError(f"the output path already exists: {output}")
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="source checkout used by the CI jobs")
    parser.add_argument("artifacts", type=Path, help="parent of the two downloaded CI artifacts")
    parser.add_argument("output", type=Path, help="new directory for the release assets")
    parser.add_argument("--linux-artifact", type=Path, help="downloaded same-run Linux CI artifact directory")
    parser.add_argument("--linux-ordinary-artifact", type=Path, help="downloaded ordinary Linux CI artifact directory")
    args = parser.parse_args()
    build(args.source, args.artifacts, args.output, args.linux_artifact, args.linux_ordinary_artifact)
