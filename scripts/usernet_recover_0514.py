#!/usr/bin/env python3
"""Verify the fixed 0.5.14 recovery evidence; does not make network requests."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from usernet_ota import verify_release_artifacts

REPO = "localzet/UserNet"
RUN = 53307545420
WORKFLOW = 411432162
RELEASE = 507699005
VERSION = "0.5.14"
BUILD = 2027010201
SHA = "9747f5648a2b0a520b552fc33f52ffe9da353782"
TAG = f"v{VERSION}"
STEM = f"usernet-stable-{VERSION}-{BUILD}"
ARTIFACTS = {
    "usernet-android-apk": (
        18468954755, "ba376bbae02d82f24b50e8a28f5df6f3fa04d27e7affd6597b69f5db21578",
        f"{STEM}.apk", f"{STEM}.apk",
    ),
    "usernet-linux-deb": (
        18469761995, "9f821d04ddd1611f972ef737f8e727039c2c2856b99bcae5d3071fb96a01b40a",
        "UserNet-linux-amd64.deb", f"{STEM}.deb",
    ),
    "usernet-windows-x64": (
        18469413220, "7b2dcf16e8dfb91ee502216653bce7fdbf2de635f9f53ea4c1c0395034f3969f",
        "UserNet-windows-amd64-setup.exe", f"{STEM}-windows-amd64-setup.exe",
    ),
    "usernet-macos-arm64": (
        18470761187, "3e3700018ec5a9596ad16572f1b7ac3260b690e4bd30b34f223c73992b039af7",
        "UserNet-macos-arm64.dmg", f"{STEM}-macos-arm64.dmg",
    ),
    "usernet-macos-amd64": (
        18470337361, "3ad78e3f97979805073cb66ab969498f67c52ac4c2c4d9bf9de249eea989a252",
        "UserNet-macos-amd64.dmg", f"{STEM}-macos-amd64.dmg",
    ),
}


def need(condition, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_metadata(run, release, artifacts, notes: str) -> None:
    need(
        run["id"] == RUN
        and run["workflow_id"] == WORKFLOW
        and run["head_sha"] == SHA
        and run["head_branch"] == "main"
        and run["event"] == "push"
        and run["path"] == ".github/workflows/desktop-builds.yml"
        and run["repository"]["full_name"] == REPO
        and run["head_repository"]["full_name"] == REPO
        and run["status"] == "completed"
        and run["conclusion"] == "failure",
        "Original workflow identity does not match",
    )
    need(
        release["id"] == RELEASE
        and release["tag_name"] == TAG
        and release["target_commitish"] == SHA
        and release["draft"] is True
        and release["prerelease"] is False
        and release["body"].rstrip("\n") == notes.rstrip("\n"),
        "Original draft identity or notes do not match",
    )
    expected_names = {item[3] for item in ARTIFACTS.values()}
    expected_names.update(("SHA256SUMS.txt", "usernet-release-origin.txt"))
    assets = release["assets"]
    need(
        len(assets) == len(expected_names)
        and {asset["name"] for asset in assets} == expected_names
        and len({asset["id"] for asset in assets}) == len(assets)
        and all(
            type(asset["id"]) is int and asset["id"] > 0
            and asset["state"] == "uploaded" and asset["size"] > 0
            for asset in assets
        ),
        "Original draft asset list does not match",
    )
    items = artifacts["artifacts"]
    need(
        artifacts["total_count"] == len(ARTIFACTS)
        and len(items) == len(ARTIFACTS)
        and {item["name"] for item in items} == set(ARTIFACTS),
        "Original workflow artifact list does not match",
    )
    for item in items:
        expected_id, digest, _, _ = ARTIFACTS[item["name"]]
        need(
            item["id"] == expected_id
            and item["digest"] == f"sha256:{digest}"
            and item["expired"] is False,
            "Original workflow artifact identity does not match",
        )


def digest(path: Path) -> bytes:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.digest()


def verify_files(draft: Path, downloaded: Path) -> None:
    verify_release_artifacts(draft, version=VERSION, build=BUILD, source_commit=SHA)
    need(
        downloaded.is_dir() and not downloaded.is_symlink()
        and {item.name for item in downloaded.iterdir()} == set(ARTIFACTS),
        "Downloaded workflow artifact directories do not match",
    )
    for directory, (_, _, original_name, release_name) in ARTIFACTS.items():
        folder = downloaded / directory
        source = folder / original_name
        target = draft / release_name
        need(
            folder.is_dir() and not folder.is_symlink()
            and set(folder.iterdir()) == {source}
            and source.is_file() and not source.is_symlink()
            and source.stat().st_size == target.stat().st_size
            and digest(source) == digest(target),
            "Draft does not match its original workflow artifact",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--notes", required=True, type=Path)
    parser.add_argument("--draft", type=Path)
    parser.add_argument("--downloaded", type=Path)
    args = parser.parse_args()
    need(bool(args.draft) == bool(args.downloaded), "Both file paths must be present")
    verify_metadata(
        json.loads(args.run.read_text()),
        json.loads(args.release.read_text()),
        json.loads(args.artifacts.read_text()),
        args.notes.read_text(),
    )
    if args.draft:
        verify_files(args.draft, args.downloaded)
    print("Fixed 0.5.14 recovery evidence verified")


if __name__ == "__main__":
    main()
