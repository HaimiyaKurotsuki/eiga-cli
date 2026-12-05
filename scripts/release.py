#!/usr/bin/env python3
"""End-to-end release/publish helper for eiga-cli.

Single entrypoint that ties together verification, version bumps, git push,
GitHub release triggering, AUR packaging checks, and AUR publishing.

Usage examples:
    python scripts/release.py status
    python scripts/release.py verify
    python scripts/release.py bump --version 0.8.3
    python scripts/release.py push
    python scripts/release.py release --version 0.8.3
    python scripts/release.py aur --version 0.8.1
    python scripts/release.py all --version 0.8.3

The script is intentionally stdlib-only. External tools are invoked when
available (git, gh, ssh, makepkg, namcap, python).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUR_REPO = "ssh://aur@aur.archlinux.org/eiga-cli-bin.git"
AUR_PACKAGE = "eiga-cli-bin"
AUR_WEB = f"https://aur.archlinux.org/packages/{AUR_PACKAGE}"
GITHUB_REPO = "HaimiyaKurotsuki/eiga-cli"


class StepError(RuntimeError):
    pass


def run(cmd: list[str], *, cwd: Path = ROOT, check: bool = True,
        capture: bool = False, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        text=True,
        capture_output=capture,
        env={**os.environ, **(env or {})},
    )
    if check and proc.returncode != 0:
        if capture:
            if proc.stdout:
                print(proc.stdout)
            if proc.stderr:
                print(proc.stderr, file=sys.stderr)
        raise StepError(f"command failed ({proc.returncode}): {' '.join(cmd)}")
    return proc


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def read_version() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("version = "):
            return line.split('"')[1]
    raise StepError("Could not read version from pyproject.toml")


def git_status() -> str:
    return run(["git", "status", "--short", "--branch"], capture=True).stdout


def git_unpushed() -> str:
    proc = run(["git", "log", "--oneline", "@{upstream}..HEAD"], capture=True, check=False)
    if proc.returncode != 0:
        return "(no upstream configured)"
    return proc.stdout.strip()


def cmd_status(_args: argparse.Namespace) -> int:
    version = read_version()
    print(f"version: {version}")
    print(f"branch:  {run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], capture=True).stdout.strip()}")
    print(f"head:    {run(['git', 'rev-parse', '--short', 'HEAD'], capture=True).stdout.strip()}")
    print("\n== git status ==")
    print(git_status().rstrip() or "(clean)")
    print("\n== unpushed commits ==")
    print(git_unpushed() or "(none)")
    print("\n== release tags ==")
    tags = run(["git", "tag", "-l", "--sort=-v:refname"], capture=True).stdout.strip().splitlines()
    print("\n".join(tags[:8]) or "(none)")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    py = sys.executable
    run([py, "scripts/bump_version.py", "--check"])
    run([py, "-m", "unittest", "discover", "-s", "tests", "-v"])
    run([py, "-m", "compileall", "-q", "main.py", "eiga_cli", "scripts"])
    run([py, "scripts/verify.py", "--skip-bundle"] if args.skip_bundle else [py, "scripts/verify.py"])
    # PKGBUILD metadata sanity
    if have("makepkg"):
        with tempfile.TemporaryDirectory(prefix="eiga-srcinfo-") as td:
            proc = subprocess.run(["makepkg", "--printsrcinfo"], cwd=str(ROOT), text=True, capture_output=True)
            if proc.returncode != 0:
                print(proc.stderr, file=sys.stderr)
                raise StepError("makepkg --printsrcinfo failed")
            Path(td, ".SRCINFO").write_text(proc.stdout, encoding="utf-8")
            current = (ROOT / ".SRCINFO").read_text(encoding="utf-8") if (ROOT / ".SRCINFO").exists() else ""
            if current != proc.stdout:
                print("warning: .SRCINFO is out of date; run: makepkg --printsrcinfo > .SRCINFO")
            else:
                print(".SRCINFO: up to date")
    else:
        print("warning: makepkg not found; skipped PKGBUILD metadata check")
    if have("namcap"):
        run(["namcap", "PKGBUILD"], check=False)
    else:
        print("warning: namcap not found; skipped namcap")
    print("\nverify: OK")
    return 0


def cmd_bump(args: argparse.Namespace) -> int:
    py = sys.executable
    if args.check:
        run([py, "scripts/bump_version.py", "--check"])
        return 0
    if not args.version:
        raise StepError("--version X.Y.Z is required (or use --check)")
    run([py, "scripts/bump_version.py", "--set", args.version])
    if have("makepkg"):
        srcinfo = run(["makepkg", "--printsrcinfo"], capture=True).stdout
        (ROOT / ".SRCINFO").write_text(srcinfo, encoding="utf-8")
        print("updated .SRCINFO")
    print(f"bumped to {args.version}; review changes, commit, then run: python scripts/release.py push")
    return 0


def cmd_push(args: argparse.Namespace) -> int:
    run(["git", "status", "--short", "--branch"])
    unpushed = git_unpushed()
    print("\n== unpushed commits ==")
    print(unpushed or "(none)")
    if not unpushed or unpushed == "(no upstream configured)":
        print("nothing to push (or no upstream).")
        if unpushed != "(no upstream configured)":
            return 0
    if not args.yes:
        print("Refusing to push without --yes. Re-run with: python scripts/release.py push --yes")
        return 2
    if not args.skip_verify:
        cmd_verify(argparse.Namespace(skip_bundle=False))
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture=True).stdout.strip()
    run(["git", "push", "-u", args.remote, branch])
    return 0


def cmd_release(args: argparse.Namespace) -> int:
    version = args.version or read_version()
    tag = version if version.startswith("v") else f"v{version}"
    if not have("gh"):
        raise StepError(
            "gh CLI not found. Trigger manually:\n"
            f"  GitHub Actions -> Release workflow -> Run workflow (leave release_tag empty for bump/release)\n"
            f"  or: gh workflow run Release -R {GITHUB_REPO}")
    if not args.yes:
        print(f"This will trigger the GitHub 'Release' workflow for {GITHUB_REPO} (tag {tag} context).")
        print("Refusing without --yes. Re-run with: python scripts/release.py release --yes")
        return 2
    cmd = ["gh", "workflow", "run", "Release", "-R", GITHUB_REPO]
    if args.ref:
        cmd += ["--ref", args.ref]
    if args.release_tag:
        cmd += ["-f", f"release_tag={args.release_tag}"]
    run(cmd)
    print("Release workflow triggered. Watch with: gh run list -R " + GITHUB_REPO)
    return 0


def _aur_check_ssh() -> None:
    proc = subprocess.run(["ssh", "-T", "-o", "BatchMode=yes", "aur@aur.archlinux.org"],
                          text=True, capture_output=True)
    out = ((proc.stdout or "") + (proc.stderr or "")).strip()
    if out:
        print(out)
    low = out.lower()
    if "successfully authenticated" in low or "welcome to aur" in low:
        return
    if "permission denied" in low or "could not resolve" in low or "connection closed" in low:
        raise StepError(
            "AUR SSH authentication failed. Ensure ~/.ssh/aur.pub is added to https://aur.archlinux.org/account "
            "and ~/.ssh/config contains a Host aur.archlinux.org entry pointing to that key.")
    # Unknown response; be conservative.
    if proc.returncode != 0:
        raise StepError(f"AUR SSH check failed (exit {proc.returncode}). Output: {out}")


def _aur_build_check() -> None:
    if not have("makepkg"):
        raise StepError("makepkg is required for AUR packaging checks")
    with tempfile.TemporaryDirectory(prefix="eiga-aur-build-") as td:
        tdp = Path(td)
        shutil.copy2(ROOT / "PKGBUILD", tdp / "PKGBUILD")
        srcinfo = run(["makepkg", "--printsrcinfo"], cwd=tdp, capture=True).stdout
        (tdp / ".SRCINFO").write_text(srcinfo, encoding="utf-8")
        print("regenerated .SRCINFO")
        # makepkg has no --noconfirm; deps must already be present.
        run(["makepkg", "-f"], cwd=tdp)
        pkgs = list(tdp.glob("*.pkg.tar.*"))
        if not pkgs:
            raise StepError("makepkg did not produce a package")
        pkg = pkgs[0]
        print(f"built: {pkg.name}")
        run(["tar", "-tf", str(pkg)])


def cmd_aur(args: argparse.Namespace) -> int:
    version = args.version or read_version()
    if not args.skip_build_check:
        _aur_build_check()
    # refresh .SRCINFO in repo
    if have("makepkg"):
        srcinfo = run(["makepkg", "--printsrcinfo"], capture=True).stdout
        (ROOT / ".SRCINFO").write_text(srcinfo, encoding="utf-8")
        print("updated repo .SRCINFO")

    if args.check_only:
        print("AUR check: OK (no publish)")
        return 0

    _aur_check_ssh()

    tmp = Path(args.workdir)
    if tmp.exists():
        shutil.rmtree(tmp)
    run(["git", "clone", AUR_REPO, str(tmp)], cwd=ROOT)
    shutil.copy2(ROOT / "PKGBUILD", tmp / "PKGBUILD")
    shutil.copy2(ROOT / ".SRCINFO", tmp / ".SRCINFO")
    run(["git", "add", "PKGBUILD", ".SRCINFO"], cwd=tmp)
    status = run(["git", "status", "--short"], cwd=tmp, capture=True).stdout.strip()
    if not status:
        print("AUR repo already up to date.")
        return 0
    run(["git", "status"], cwd=tmp)
    msg = args.message or f"Update to {version}"
    if not args.yes:
        print(f"Refusing to commit/push without --yes. Commit message would be: {msg}")
        print(f"AUR workdir left at: {tmp}")
        return 2
    run(["git", "commit", "-m", msg], cwd=tmp)
    run(["git", "push", "-u", "origin", "master"], cwd=tmp)
    if not args.keep_workdir:
        shutil.rmtree(tmp)
        print(f"cleaned {tmp}")
    print(f"AUR package: {AUR_WEB}")
    return 0

def cmd_build(args: argparse.Namespace) -> int:
    py = sys.executable
    if args.target == "aur":
        _aur_build_check()
        print("AUR package build: OK")
        return 0
    if args.target == "binary":
        run([py, "scripts/install_build_deps.py"])
        run([py, "-m", "PyInstaller", "--clean", "--noconfirm", "eiga-cli.spec"])
        binary = ROOT / "dist" / ("eiga-cli.exe" if os.name == "nt" else "eiga-cli")
        if not binary.exists():
            raise StepError(f"binary not found: {binary}")
        run([py, "scripts/check_bundle.py", str(binary), args.arch or ("windows-x86_64" if os.name == "nt" else "linux-x86_64")])
        run([str(binary), "--version"])
        run([str(binary), "--player-version"], check=False)
        print(f"binary build: OK ({binary})")
        return 0
    raise StepError(f"unknown build target: {args.target}")


def cmd_all(args: argparse.Namespace) -> int:
    version = args.version or read_version()
    print(f"== end-to-end release pipeline (version {version}) ==")

    print("\n[1/5] verify")
    cmd_verify(argparse.Namespace(skip_bundle=False))

    if args.bump:
        print("\n[2/5] bump version")
        cmd_bump(argparse.Namespace(version=version, check=False))
    else:
        print("\n[2/5] bump version (skipped; pass --bump --version X.Y.Z)")

    print("\n[3/5] push")
    if args.push:
        cmd_push(argparse.Namespace(yes=args.yes, skip_verify=True, remote=args.remote))
    else:
        print("skipped (pass --push)")

    print("\n[4/5] trigger GitHub release")
    if args.release:
        cmd_release(argparse.Namespace(version=version, yes=args.yes, ref=args.ref, release_tag=args.release_tag))
    else:
        print("skipped (pass --release)")

    print("\n[5/5] AUR publish")
    if args.aur:
        cmd_aur(argparse.Namespace(
            version=version, skip_build_check=False, check_only=False,
            workdir=args.aur_workdir, message=args.aur_message,
            yes=args.yes, keep_workdir=args.keep_aur_workdir,
        ))
    else:
        print("skipped (pass --aur)")

    print("\nall: done")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("status", help="Show version/branch/tag/commit status")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("verify", help="Run tests/checks (version, unittest, compileall, neutrality)")
    s.add_argument("--skip-bundle", action="store_true", help="Skip binary bundle smoke checks")
    s.set_defaults(func=cmd_verify)

    s = sub.add_parser("bump", help="Bump tracked version files (and regenerate .SRCINFO)")
    s.add_argument("--version", help="New version X.Y.Z")
    s.add_argument("--check", action="store_true", help="Only check version consistency")
    s.set_defaults(func=cmd_bump)

    s = sub.add_parser("push", help="Verify then push current branch")
    s.add_argument("--yes", action="store_true", help="Actually push (required)")
    s.add_argument("--skip-verify", action="store_true")
    s.add_argument("--remote", default="origin")
    s.set_defaults(func=cmd_push)

    s = sub.add_parser("release", help="Trigger GitHub Release workflow via gh")
    s.add_argument("--version", help="Version/tag context (default: pyproject version)")
    s.add_argument("--ref", help="Git ref to run workflow from")
    s.add_argument("--release-tag", help="Resume existing release tag (workflow input)")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(func=cmd_release)

    s = sub.add_parser("aur", help="Build/check PKGBUILD and publish to AUR")
    s.add_argument("--version", help="Version label (default: pyproject version)")
    s.add_argument("--skip-build-check", action="store_true")
    s.add_argument("--check-only", action="store_true", help="Do not clone/push AUR repo")
    s.add_argument("--workdir", default="/tmp/aur-eiga-cli-bin")
    s.add_argument("--message", help="Commit message")
    s.add_argument("--yes", action="store_true", help="Actually commit/push")
    s.add_argument("--keep-workdir", action="store_true")
    s.set_defaults(func=cmd_aur)

    s = sub.add_parser("build", help="Build/package checks")
    s.add_argument("--target", choices=["aur", "binary"], default="aur")
    s.add_argument("--arch", help="Bundle target for check_bundle.py (binary target)")
    s.set_defaults(func=cmd_build)

    s = sub.add_parser("all", help="End-to-end: verify -> (bump) -> push -> release -> aur")
    s.add_argument("--version", help="Version (default: pyproject version)")
    s.add_argument("--bump", action="store_true", help="Bump version files first")
    s.add_argument("--push", action="store_true", help="Push current branch")
    s.add_argument("--release", action="store_true", help="Trigger GitHub release workflow")
    s.add_argument("--aur", action="store_true", help="Publish PKGBUILD/.SRCINFO to AUR")
    s.add_argument("--yes", action="store_true", help="Confirm destructive/publish actions")
    s.add_argument("--remote", default="origin")
    s.add_argument("--ref", help="Workflow ref")
    s.add_argument("--release-tag", help="Resume existing release tag")
    s.add_argument("--aur-workdir", default="/tmp/aur-eiga-cli-bin")
    s.add_argument("--aur-message")
    s.add_argument("--keep-aur-workdir", action="store_true")
    s.set_defaults(func=cmd_all)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except StepError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
