#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the installable ZIP for the IngeTrazo catalog.

IngeTrazo installs either a single ``.py`` file or a ``.zip`` holding
**exactly one folder with an ``__init__.py``** inside (a Python package).
This extension is multi-file, so it ships as ``dist/igz_smooth_edges.zip``
with one top folder, ``igz_smooth_edges/``.

Usage (from the repository root)::

    python build_dist.py

It writes two files, both git-ignored and both uploaded to the GitHub
Release whose tag is referenced by the catalog entry:

* ``dist/igz_smooth_edges.zip``            — the package IngeTrazo installs;
* ``dist/igz_smooth_edges.zip.sha256``     — ``sha256sum`` format,
  ``<hash>  <file>``, the same value that goes into the catalog TOML.

The ZIP is reproducible: members are sorted and every entry gets a fixed
timestamp, so rebuilding the same sources yields the same SHA-256.
"""
from __future__ import annotations

import hashlib
import os
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG = "igz_smooth_edges"
DIST = ROOT / "dist"
ZIP = DIST / f"{PKG}.zip"
SHA = DIST / f"{PKG}.zip.sha256"

#: Fixed modification time for every member -> reproducible ZIP.
STAMP = (2026, 11, 24, 0, 0, 0)
SKIP_DIRS = {"__pycache__"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def package_version() -> str:
    """Read ``VERSION`` from the package's ``__init__.py``."""
    init = ROOT / PKG / "__init__.py"
    text = init.read_text(encoding="utf-8")
    match = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if match is None:
        raise SystemExit(f"build_dist: VERSION not found in {init}")
    return match.group(1)


def collect() -> list[tuple[Path, str]]:
    """Every file of the package, sorted by its path inside the ZIP."""
    entries: list[tuple[Path, str]] = []
    for base, dirs, files in os.walk(ROOT / PKG):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            full = Path(base) / name
            if full.suffix in SKIP_SUFFIXES:
                continue
            entries.append((full, full.relative_to(ROOT / PKG).as_posix()))
    entries.sort(key=lambda item: item[1])
    return entries


def main() -> int:
    version = package_version()
    entries = collect()
    if not entries:
        raise SystemExit(f"build_dist: {PKG}/ has no files")
    if f"{PKG}/__init__.py" not in {f"{PKG}/{rel}" for _, rel in entries}:
        raise SystemExit(f"build_dist: {PKG}/__init__.py is missing")

    DIST.mkdir(exist_ok=True)
    ZIP.unlink(missing_ok=True)

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for full, rel in entries:
            info = zipfile.ZipInfo(f"{PKG}/{rel}", date_time=STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, full.read_bytes())

    digest = hashlib.sha256(ZIP.read_bytes()).hexdigest()
    SHA.write_text(f"{digest}  {ZIP.name}\n", encoding="ascii", newline="\n")

    print(f"{PKG} {version} -> dist/{ZIP.name} ({len(entries)} files, "
          f"{ZIP.stat().st_size} bytes)")
    print(f"sha256 = {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
