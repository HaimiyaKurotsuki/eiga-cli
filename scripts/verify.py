"""Run the repository's offline checks, plus binary checks when a build exists.

Usage:
    python scripts/verify.py
    python scripts/verify.py --binary dist/eiga-cli --target linux-x86_64

The first three steps match CI. If a built binary is present, the archive guard
and smoke flags are added; pass --skip-bundle to leave those out.
"""

from __future__ import annotations

import argparse
import platform
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def detect_target() -> str:
    """Best-effort target name for the host running the verification."""
    if sys.platform.startswith("win"):
        return "windows-x86_64"
    machine = platform.machine().lower()
    if machine in {"aarch64", "arm64"}:
        return "linux-aarch64"
    return "linux-x86_64"


def run_step(label: str, command: list[str], *, capture: bool = False) -> None:
    """Run one check from the repository root, stopping on the first failure."""
    print(f"\n==> {label}")
    try:
        subprocess.run(command, cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL if capture else None)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"{label} failed: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", help="built binary to check; auto-detected by default")
    parser.add_argument("--target", help="check_bundle target; auto-detected by default")
    parser.add_argument("--skip-bundle", action="store_true",
                        help="run only the offline source checks")
    args = parser.parse_args(argv)

    run_step("unittest", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"])
    run_step("compileall", [sys.executable, "-m", "compileall", "-q",
                            "main.py", "eiga_cli", "src", "scripts"])
    run_step("version check", [sys.executable, "scripts/bump_version.py", "--check"])

    # Core must stay source-neutral.
    print("\n==> core neutrality")
    bad = []
    pat = re.compile(r"moviesda|isaidub|\byts\b|tamil|dubbed|english", re.I)
    for rel in ["eiga_cli", "config/config.json"]:
        target = ROOT / rel
        files = [target] if target.is_file() else [f for f in target.rglob('*') if f.is_file() and '__pycache__' not in f.parts]
        for f in files:
            try:
                text = f.read_text(encoding='utf-8')
            except Exception:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if pat.search(line):
                    bad.append(f"{f.relative_to(ROOT)}:{i}:{line}")
    if bad:
        print("\n".join(bad))
        raise SystemExit("Core neutrality check failed: site-specific terms found in core/config")

    # The legacy `src.*` package is only a compatibility surface. Core code must
    # import the `eiga_cli` package directly so the shims can be removed cleanly.
    print("\n==> core import boundary")
    import_pat = re.compile(r"^\s*(?:from|import)\s+src(?:\.|\s|$)")
    boundary_bad = []
    targets = [ROOT / "main.py", *sorted((ROOT / "eiga_cli").rglob("*.py"))]
    for target in targets:
        text = target.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), 1):
            if import_pat.match(line):
                boundary_bad.append(
                    f"{target.relative_to(ROOT)}:{line_number}:{line}")
    if boundary_bad:
        print("\n".join(boundary_bad))
        raise SystemExit("Core import boundary failed: core must not import src.*")

    if args.skip_bundle:
        return 0

    binary = Path(args.binary) if args.binary else None
    if binary is None:
        candidates = [ROOT / "dist" / "eiga-cli", ROOT / "dist" / "eiga-cli.exe"]
        binary = next((path for path in candidates if path.is_file()), None)
    if binary is None:
        print("\nNo built binary found in dist/; skipping archive and smoke checks.")
        return 0
    if not binary.is_file():
        raise SystemExit(f"Binary does not exist: {binary}")

    target = args.target or detect_target()
    run_step("archive guard", [sys.executable, "scripts/check_bundle.py",
                               str(binary), target])
    for flags in (["--help"], ["--player-version"], ["--_yt-dlp", "--version"]):
        run_step(f"smoke {' '.join(flags)}", [str(binary), *flags], capture=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
