"""Builds the wheels of th-tool for PyPI: the Python package of core-utils (th-tool-python/ of a release tag) and the
native binary of th-tool-native (the same version), one wheel per platform.

    python scripts/build-wheels.py VERSION CORE_UTILS_DIR ARCHIVES_DIR OUT_DIR

CORE_UTILS_DIR: a checkout of krm-demo/core-utils at the tag VERSION (only th-tool-python/ is read).
ARCHIVES_DIR: the five archives of the th-tool-native release VERSION, checked against its checksums file.

A wheel is a zip (PEP 427): th_tool/*.py, the binary in th_tool-VERSION.data/scripts/ (pip puts it next to python,
where th_tool.find_binary() looks first after TH_TOOL_BIN), LICENSE and NOTICE of the binary, METADATA from
pyproject.toml. The Linux tag comes from the binary: the newest GLIBC_x.y it needs (manylinux_2_y). The macOS tags are
fixed (11.0 arm64, 10.15 x64): the binaries say "minos 26.0" / "15.0" (the SDK of the runner), yet macOS does not
enforce it, and they run on older versions (macOS 14.4 arm64 checked), like the binaries of Homebrew. Only the standard library: no build backend, the same bytes for the same input.
"""

import base64
import hashlib
import io
import re
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path

TARGETS = {  # th-tool-native target -> (archive suffix, binary name, platform tag; {glibc}: read from the binary)
    "linux-x64": (".tar.gz", "th-tool", "manylinux_2_{glibc}_x86_64"),
    "linux-arm64": (".tar.gz", "th-tool", "manylinux_2_{glibc}_aarch64"),
    "macos-arm64": (".tar.gz", "th-tool", "macosx_11_0_arm64"),
    "macos-x64": (".tar.gz", "th-tool", "macosx_10_15_x86_64"),
    "windows-x64": (".zip", "th-tool.exe", "win_amd64"),
}
FIXED_TIME = (2020, 1, 1, 0, 0, 0)  # the same bytes for the same input


def glibc_minor(binary: bytes) -> int:
    versions = [int(m) for m in re.findall(rb"GLIBC_2\.(\d+)", binary)]
    if not versions:
        raise SystemExit("no GLIBC_2.x in the Linux binary")
    return max(versions)


def unpack(archive: Path, name: str) -> dict:
    """The binary, LICENSE and NOTICE of an archive of th-tool-native."""
    files = {}
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                files[info.filename.split("/")[-1]] = z.read(info)
    else:
        with tarfile.open(archive) as t:
            for member in t.getmembers():
                if member.isfile():
                    files[member.name.split("/")[-1]] = t.extractfile(member).read()
    missing = {name, "LICENSE", "NOTICE"} - files.keys()
    if missing:
        raise SystemExit(f"{archive.name}: no {', '.join(sorted(missing))}")
    return files


def metadata(project: dict, version: str, readme: str) -> str:
    lines = ["Metadata-Version: 2.4", f"Name: {project['name']}", f"Version: {version}",
             f"Summary: {project['description']}", f"Requires-Python: {project['requires-python']}",
             f"License-Expression: {project['license']}", "License-File: LICENSE", "License-File: NOTICE"]
    lines += [f"Author: {a['name']}" for a in project.get("authors", [])]
    if project.get("keywords"):
        lines.append("Keywords: " + ",".join(project["keywords"]))
    lines += [f"Classifier: {c}" for c in project.get("classifiers", []) if c != "Operating System :: OS Independent"]
    lines += [f"Project-URL: {k}, {v}" for k, v in project.get("urls", {}).items()]
    lines.append("Description-Content-Type: text/markdown")
    return "\n".join(lines) + "\n\n" + readme


def record_line(name: str, data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    return f"{name},sha256={digest},{len(data)}"


def write_wheel(out: Path, dist: str, version: str, tag: str, entries: list) -> Path:
    """entries: (name in the wheel, bytes, executable)"""
    info = f"{dist}-{version}.dist-info"
    wheel_meta = f"Wheel-Version: 1.0\nGenerator: pypi-native build-wheels.py\nRoot-Is-Purelib: false\nTag: py3-none-{tag}\n"
    entries = entries + [(f"{info}/WHEEL", wheel_meta.encode(), False)]
    record = "\n".join(record_line(n, d) for n, d, _ in entries) + f"\n{info}/RECORD,,\n"
    entries.append((f"{info}/RECORD", record.encode(), False))
    path = out / f"{dist}-{version}-py3-none-{tag}.whl"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data, executable in entries:
            zi = zipfile.ZipInfo(name, FIXED_TIME)
            zi.external_attr = (0o100755 if executable else 0o100644) << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
    return path


def main(version: str, core_utils: Path, archives: Path, out: Path) -> None:
    source = core_utils / "th-tool-python"
    project = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    readme = (source / project.get("readme", "README.md")).read_text(encoding="utf-8")
    dist = project["name"].replace("-", "_")
    package = sorted((source / "src" / "th_tool").glob("*.py"))
    if not package:
        raise SystemExit(f"{source}/src/th_tool has no Python files")
    # the version of an installed package comes from its metadata (importlib.metadata), nothing to patch in the sources
    python = [(f"th_tool/{p.name}", p.read_bytes(), False) for p in package]

    checksums = {}
    for line in next(archives.glob("*-checksums.txt")).read_text().splitlines():
        digest, name = line.split()
        checksums[name] = digest
    out.mkdir(parents=True, exist_ok=True)
    for target, (suffix, name, tag) in TARGETS.items():
        archive = archives / f"th-tool-{version}-{target}{suffix}"
        data = archive.read_bytes()
        if hashlib.sha256(data).hexdigest() != checksums.get(archive.name):
            raise SystemExit(f"{archive.name}: the SHA-256 is not the one of the checksums file")
        files = unpack(archive, name)
        binary = files[name]
        if "{glibc}" in tag:
            tag = tag.format(glibc=glibc_minor(binary))
        info = f"{dist}-{version}.dist-info"
        entries = python + [
            (f"{dist}-{version}.data/scripts/{name}", binary, True),
            (f"{info}/licenses/LICENSE", files["LICENSE"], False),
            (f"{info}/licenses/NOTICE", files["NOTICE"], False),
            (f"{info}/METADATA", metadata(project, version, readme).encode(), False),
        ]
        wheel = write_wheel(out, dist, version, tag, entries)
        print(f"{wheel.name}  {wheel.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
