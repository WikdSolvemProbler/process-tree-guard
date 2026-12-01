#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Package the checked x86-64 ordinary helper with the matching Cargo source."""

from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
import json
from os import link
from pathlib import Path
import re
from subprocess import PIPE, run
import sys
from tempfile import TemporaryDirectory
from tarfile import TarInfo, open as tar_open
import tomllib


TARGET = "x86_64-unknown-linux-gnu"
HELPER = "ordinary-linux-helper"


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rebuild_helper(crate_data, stem, parent, helper):
    with TemporaryDirectory(prefix=".ptg-ordinary-rebuild-", dir=parent) as temporary:
        work = Path(temporary).resolve()
        with tar_open(fileobj=BytesIO(crate_data), mode="r:gz") as crate:
            crate.extractall(work, filter="data")
        source = work / stem
        target_dir = work / "target"
        command = [
            "cargo", "build", "--release", "--locked", "--offline", "--lib",
            "--features", "linux-ordinary-library", "--target", TARGET,
            "--target-dir", str(target_dir), "--message-format=json-render-diagnostics",
        ]
        result = run(command, cwd=source, stdout=PIPE, text=True)
        if result.returncode:
            sys.stderr.write(result.stdout)
            result.check_returncode()
        records = [json.loads(line) for line in result.stdout.splitlines()]
        require([record["success"] for record in records if record["reason"] == "build-finished"] == [True],
                "Cargo did not report one successful extracted-source build")
        libraries = [
            record for record in records if record["reason"] == "compiler-artifact"
            and record.get("manifest_path") == str(source / "Cargo.toml")
            and record["target"]["name"] == "process_tree_guard" and record["target"]["kind"] == ["lib"]
            and "linux-ordinary-library" in record["features"]
        ]
        require(len(libraries) == 1, "expected one rebuilt ordinary library")
        output_dirs = [
            Path(record["out_dir"]).resolve(strict=True)
            for record in records if record["reason"] == "build-script-executed"
            and record["package_id"] == libraries[0]["package_id"]
            and "ptg_linux_ordinary_build" in record["cfgs"]
        ]
        require(len(output_dirs) == 1 and output_dirs[0].name == "out"
                and output_dirs[0].parent.parent == target_dir / TARGET / "release" / "build",
                "expected one ordinary build-script output in the fresh target directory")
        require((output_dirs[0] / HELPER).read_bytes() == helper,
                "helper from the packaged source differs from the checked build")
        print(f"Matched helper built from packaged source: {digest(helper)}")


def build(manifest, target_dir, checked, output, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "invalid source commit")
    package = tomllib.loads(manifest.read_text(encoding="utf-8"))["package"]
    require(package["name"] == "process-tree-guard", "unexpected Cargo package")
    version = package["version"]
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", version),
            "invalid Cargo version")
    source_stem = f"process-tree-guard-{version}"
    crate_name = f"{source_stem}.crate"
    crate_path = target_dir / "package" / crate_name
    crate_data = crate_path.read_bytes()
    with tar_open(fileobj=BytesIO(crate_data), mode="r:gz") as crate:
        vcs_entries = [entry for entry in crate if entry.name == f"{source_stem}/.cargo_vcs_info.json"]
        require(len(vcs_entries) == 1 and vcs_entries[0].isfile(), "expected one Cargo VCS record")
        vcs = json.load(crate.extractfile(vcs_entries[0]))
        generated = {".cargo_vcs_info.json", "Cargo.toml", "Cargo.lock"}
        entries = crate.getmembers()
        original = [entry for entry in entries if entry.name == f"{source_stem}/Cargo.toml.orig"]
        require(len(original) == 1 and original[0].isfile(), "expected packaged original manifest")
        for entry in entries:
            relative = Path(entry.name).relative_to(source_stem)
            if entry.isdir() or relative.as_posix() in generated:
                continue
            source = manifest if relative.as_posix() == "Cargo.toml.orig" else manifest.parent / relative
            require(entry.isfile() and ".." not in relative.parts
                    and crate.extractfile(entry).read() == source.read_bytes(),
                    f"packaged source differs from checkout: {relative}")
    require(vcs["git"]["sha1"] == commit and vcs["git"].get("dirty", False) is False
            and vcs["path_in_vcs"] == "", "source package must come from the clean checked revision")

    helper = (checked / f"{HELPER}.elf").read_bytes()
    receipt = (checked / "BUILD-RECEIPT.txt").read_bytes()
    sums = (checked / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    for name, data in ((f"{HELPER}.elf", helper), ("BUILD-RECEIPT.txt", receipt)):
        matching = [line for line in sums if line[66:] == name]
        require(matching == [f"{digest(data)}  {name}"], f"unexpected build digest for {name}")
    require(receipt.splitlines()[:2] == [f"git_commit={commit}".encode(), f"target={TARGET}".encode()],
            "helper build receipt differs from the source revision or target")
    rebuild_helper(crate_data, source_stem, target_dir, helper)

    provenance = {
        "commit": commit, "version": version, "target": TARGET,
        "helper_sha256": digest(helper), "source_sha256": digest(crate_data),
        "build_receipt_sha256": digest(receipt),
    }
    files = {
        HELPER: (helper, 0o755),
        crate_name: (crate_data, 0o644),
        "provenance.json": ((json.dumps(provenance, indent=2) + "\n").encode(), 0o644),
    }
    checksums = "".join(f"{digest(data)}  {name}\n" for name, (data, _) in files.items())
    files["SHA256SUMS"] = (checksums.encode("ascii"), 0o644)
    stem = f"{source_stem}-ordinary-{TARGET}"
    destination = output / f"{stem}.tar.gz"
    with TemporaryDirectory(prefix=".ptg-ordinary-", dir=output) as directory:
        temporary = Path(directory) / destination.name
        with temporary.open("xb") as stream, GzipFile(fileobj=stream, mode="wb", filename="", mtime=0) as compressed:
            with tar_open(fileobj=compressed, mode="w|") as archive:
                for name, (data, mode) in files.items():
                    entry = TarInfo(f"{stem}/{name}")
                    entry.mode = mode
                    entry.size = len(data)
                    archive.addfile(entry, BytesIO(data))
        with tar_open(temporary, "r:gz") as archive:
            require(archive.getnames() == [f"{stem}/{name}" for name in files], "unexpected archive members")
            for name, (data, mode) in files.items():
                entry = archive.getmember(f"{stem}/{name}")
                require(entry.isfile() and entry.mode == mode and archive.extractfile(entry).read() == data,
                        f"failed archive readback for {name}")
        # A same-filesystem hard link installs the verified file without replacing an existing name.
        link(temporary, destination)


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("usage: package-linux-ordinary.py MANIFEST CARGO_TARGET_DIR BUILD_OUTPUT RELEASE_OUTPUT COMMIT")
    build(*map(Path, sys.argv[1:5]), sys.argv[5])
