"""Produce a complete, validated reading kit without reusing previous outputs."""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import subprocess
import sys
import tomllib
from tempfile import TemporaryDirectory

import pypdfium2 as pdfium

from paths import ROOT

PREVIEWS = {
    "contents": ("00-Start-Guide.pdf", 2),
    "story": ("01-Comic-Tenses-Storybook.pdf", 16),
    "grammar": ("01-Comic-Tenses-Storybook.pdf", 17),
}


def check_environment() -> None:
    """Validate the interpreter and installed packages even when setup was skipped."""
    expected = (ROOT / ".python-version").read_text().strip()
    if sys.version.split()[0] != expected:
        raise SystemExit(f"Expected Python {expected}. Run ./build.sh to refresh dependencies.")
    with (ROOT / "uv.lock").open("rb") as f:
        packages = tomllib.load(f)["package"]
    for package in packages:
        if "registry" not in package["source"]:
            continue
        name = package["name"]
        try:
            actual = version(name)
        except PackageNotFoundError:
            actual = "missing"
        if actual != package["version"]:
            raise SystemExit(f"Unexpected {name} version ({actual}). Run ./build.sh to refresh dependencies.")


def render_previews(folder: Path) -> None:
    target = folder / "preview"
    target.mkdir()
    for name, (file, page_no) in PREVIEWS.items():
        with pdfium.PdfDocument(folder / "pdf" / file) as doc:
            page = doc[page_no - 1]
            bitmap = page.render(scale=1560 / page.get_height())
            bitmap.to_pil().save(target / f"{name}.png", compress_level=9)
            bitmap.close()
            page.close()


def build(folder: Path) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        UPWORD_OUTPUT=folder.relative_to(ROOT).as_posix(),
        PYTHONHASHSEED="0",
        TZ="UTC",
        SOURCE_DATE_EPOCH="946684800",
        PYTHONUTF8="1",
    )
    python = sys.executable
    for command in [
        [python, "data/lexicon/build.py", "--check"],
        [python, "scripts/build_comic.py"],
        [python, "scripts/verify_comic.py"],
        [python, "scripts/build_pdfs.py"],
        ["node", "scripts/verify_comic_web.cjs"],
        [python, "scripts/package.py"],
    ]:
        subprocess.run(command, cwd=ROOT, env=env, check=True)

    render_previews(folder)
    hashes = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(folder).as_posix()
        with path.open("rb") as stream:
            hashes[relative] = hashlib.file_digest(stream, "sha256").hexdigest()
    (folder / "SHA256SUMS").write_text(
        "".join(f"{sha}  {name}\n" for name, sha in hashes.items()), encoding="utf-8", newline="\n"
    )
    return hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-reproducible", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Checks require Python without -O.")
    check_environment()
    scratch = ROOT / "tmp"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch, prefix="build-") as staging:
        first = Path(staging) / "edition"
        hashes = build(first)
        if args.check_reproducible:
            other = build(Path(staging) / "second edition")
            mismatched = sorted(k for k in hashes.keys() | other.keys() if hashes.get(k) != other.get(k))
            if mismatched:
                raise SystemExit("Non-reproducible output: " + ", ".join(mismatched))
            print(f"Reproducible: all {len(hashes)} SHA-256 values match.")

        # Keep the existing reading kit until the new kit has passed every check.
        for relative in [*hashes, "SHA256SUMS"]:
            dest = ROOT / "output" / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            (first / relative).replace(dest)

    print("Ready: output/START.html and output/Comic-Tenses-Suite.zip")


if __name__ == "__main__":
    main()
