# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Published versions of the program: which one is newer and which file is for this computer.

Nothing here uses the network or Qt: ``gui.updates`` asks GitHub and downloads the file.
"""

from __future__ import annotations

import platform
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass

__all__ = ["PAGE", "RELEASES_API", "Offer", "Package", "Release", "find_offer",
           "parse_version", "read_releases", "system_suffix"]

REPOSITORY = "marcel1983/OpenFEMConex"
PAGE = f"https://github.com/{REPOSITORY}/releases"
# the list and not "releases/latest": GitHub leaves out of that one the versions marked as
# pre-release, which is how package.yml creates them
RELEASES_API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30"

Version = tuple[int, int, int]


@dataclass(frozen=True)
class Package:
    """File of a version for one system."""

    name: str
    url: str
    size: int
    sha256: str = ""
    """Empty when GitHub does not give it."""


@dataclass(frozen=True)
class Release:
    version: Version
    notes: str
    page: str
    packages: tuple[Package, ...] = ()

    @property
    def name(self) -> str:
        return ".".join(map(str, self.version))

    def package(self, suffix: str) -> Package | None:
        """The file whose name ends in ``suffix`` (see ``system_suffix``)."""
        return next((p for p in self.packages if suffix and p.name.endswith(suffix)), None)


@dataclass(frozen=True)
class Offer:
    """What there is above the installed version."""

    release: Release | None = None
    """The newest version that this computer can use, or None when there is none."""
    package: Package | None = None
    """Its file; None on a system without a published file."""
    newer: tuple[Release, ...] = ()
    """Every version from the installed one to ``release``, newest first."""
    waiting: Release | None = None
    """A version still newer whose file for this system is not published yet."""


def parse_version(tag: str) -> Version | None:
    """(0, 25, 0) of ``v0.25.0``; None for any other form of tag."""
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag.strip())
    return tuple(int(n) for n in found.groups()) if found else None


def system_suffix(system: str = sys.platform, machine: str | None = None) -> str:
    """End of the name of the file for this computer (see package.yml), "" if none."""
    machine = (platform.machine() if machine is None else machine).lower()
    if system == "win32":
        return "-windows-x64.zip" if machine in ("amd64", "x86_64", "arm64") else ""
    if system == "darwin":
        return "-macos-arm64.zip" if machine == "arm64" else ""
    if system.startswith("linux"):
        return "-linux-x86_64.tar.gz" if machine in ("x86_64", "amd64") else ""
    return ""


def _package(asset: dict) -> Package | None:
    name, url = str(asset.get("name", "")), str(asset.get("browser_download_url", ""))
    size = asset.get("size")
    # an upload that is not finished, or a file that is not of this repository
    if (asset.get("state") != "uploaded" or not isinstance(size, int) or size <= 0
            or not url.lower().startswith(f"{PAGE}/download/".lower())
            or not re.fullmatch(r"[\w.+-]+", name)):
        return None
    digest = str(asset.get("digest") or "").lower()
    found = re.fullmatch(r"sha256:([0-9a-f]{64})", digest)
    return Package(name, url, size, found[1] if found else "")


def read_releases(data: object) -> list[Release]:
    """Published versions in the answer of GitHub, newest first. Raises ValueError when it
    is not a list of releases."""
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ValueError("not a list of releases")
    out = []
    for item in data:
        version = parse_version(str(item.get("tag_name", "")))
        if version is None or item.get("draft"):
            continue
        packages = tuple(p for a in item.get("assets") or () if (p := _package(a)))
        out.append(Release(version, str(item.get("body") or "").strip(),
                           f"{PAGE}/tag/{item['tag_name']}", packages))
    return sorted(out, key=lambda r: r.version, reverse=True)


def find_offer(releases: Iterable[Release], installed: str, suffix: str) -> Offer:
    """What to offer to someone with the version ``installed``.

    The files of a version take a while to appear after it is published. Until then the
    offer is the version before it, if that one is also newer than the installed one.
    """
    current = parse_version(installed)
    if current is None:
        raise ValueError(f"version {installed!r}")
    newer = sorted((r for r in releases if r.version > current),
                   key=lambda r: r.version, reverse=True)
    if not newer:
        return Offer()
    if not suffix:
        return Offer(newer[0], None, tuple(newer))
    ready = next((r for r in newer if r.package(suffix)), None)
    waiting = newer[0] if newer[0] is not ready else None
    if ready is None:
        return Offer(waiting=waiting)
    return Offer(ready, ready.package(suffix),
                 tuple(r for r in newer if r.version <= ready.version), waiting)
