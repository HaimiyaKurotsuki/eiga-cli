"""Resolve the next eiga-cli release version for GitHub Actions.

This script is intentionally small and testable. It replaces the inline Python
that used to live in ``.github/workflows/release.yml``.

Modes:
  - normal: compute the next stable version from the triggering commit message
    (``[major]`` / ``[minor]`` / default patch), bump tracked version files via
    ``scripts/bump_version.py``, and emit outputs.
  - resume: validate ``RELEASE_TAG`` against the already-bumped files and emit
    outputs without changing files.

Outputs (written to ``GITHUB_OUTPUT`` when set): version, tag, bump, resume.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def git(args: list[str], *, cwd: Path | None = None) -> str:
    proc = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(
            f"git {' '.join(args)} failed with exit code {proc.returncode}: "
            f"{proc.stderr.strip() or '(no stderr)'}"
        )
    return proc.stdout.strip()


def remote_tag_sha(ref: str, *, cwd: Path | None = None) -> str | None:
    # Do not use --exit-code: exit 2 means "no match", but 128 means an
    # auth/network error. A clean lookup returns 0 either way.
    lines = [line for line in git(["ls-remote", "--tags", "origin", ref], cwd=cwd).splitlines() if line.strip()]
    return lines[0].split()[0] if lines else None


def read_current_version(root: Path) -> tuple[str, int, int, int]:
    pyproject = root / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not m:
        raise SystemExit("Could not read version from pyproject.toml")
    current = m.group(1)
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", current)
    if not match:
        raise SystemExit(f"Unsupported version format in pyproject.toml: {current!r}")
    major, minor, patch = (int(part) for part in match.groups())
    return current, major, minor, patch


def resolve_release(
    root: Path,
    *,
    release_tag: str = "",
    bump_commit_message: str | None = None,
) -> dict[str, str]:
    current, major, minor, patch = read_current_version(root)
    release_tag = (release_tag or "").strip()

    if release_tag:
        if not re.fullmatch(r"v\d+\.\d+\.\d+", release_tag):
            raise SystemExit(f"Invalid release_tag: {release_tag!r}")
        if release_tag != f"v{current}":
            raise SystemExit(
                f"release_tag {release_tag} does not match version files ({current}); "
                "refusing to resume with a mismatched version"
            )
        subprocess.run(
            [sys.executable, "scripts/bump_version.py", "--check"],
            check=True,
            cwd=str(root),
        )
        return {"version": current, "tag": release_tag, "bump": "resume", "resume": "true"}

    message = (bump_commit_message if bump_commit_message is not None else git(["log", "-1", "--pretty=%B"], cwd=root)).lower()
    if "[major]" in message:
        major, minor, patch = major + 1, 0, 0
        bump = "major"
    elif "[minor]" in message:
        major, minor, patch = major, minor + 1, 0
        bump = "minor"
    else:
        patch += 1
        bump = "patch"

    for _ in range(100):
        if remote_tag_sha(f"refs/tags/v{major}.{minor}.{patch}", cwd=root) is None:
            break
        patch += 1
    else:
        raise SystemExit("Could not find a free patch version after 100 attempts")

    new_version = f"{major}.{minor}.{patch}"
    new_tag = f"v{new_version}"
    subprocess.run(
        [sys.executable, "scripts/bump_version.py", "--set", new_version],
        check=True,
        cwd=str(root),
    )
    return {"version": new_version, "tag": new_tag, "bump": bump, "resume": "false"}


def write_github_output(values: dict[str, str], output_path: str | None) -> None:
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as out:
        for key, value in values.items():
            out.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root (default: .)")
    parser.add_argument("--release-tag", default=os.environ.get("RELEASE_TAG", ""),
                        help="resume an existing release tag (or $RELEASE_TAG)")
    parser.add_argument("--commit-message", default=None,
                        help="override commit message used for bump selection (testing)")
    parser.add_argument("--print", action="store_true", dest="print_only",
                        help="print values to stdout")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    result = resolve_release(root, release_tag=args.release_tag, bump_commit_message=args.commit_message)
    write_github_output(result, os.environ.get("GITHUB_OUTPUT"))
    if args.print_only or not os.environ.get("GITHUB_OUTPUT"):
        for key, value in result.items():
            print(f"{key}={value}")
    else:
        # Keep a human-readable line in logs.
        current, *_ = read_current_version(root) if result["resume"] == "true" else (result["version"],)
        if result["resume"] == "true":
            print(f"resume {result['tag']}")
        else:
            # current version after bump is the new one; show tag/bump.
            print(f"resolved {result['tag']} ({result['bump']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
