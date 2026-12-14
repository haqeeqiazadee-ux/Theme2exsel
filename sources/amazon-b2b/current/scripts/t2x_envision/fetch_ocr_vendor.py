"""Fetch the OCR library the Envision assistant widget serves from the store, and verify every file.

The widget (roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-assistant-widget.js, readText) reads the
text on a visitor's photo in the browser with tesseract.js. The store serves the library itself (no third-party
host): these files go to wp-content/mu-plugins/envision-assistant-ocr/ with the plugin. They are not kept in the
repository (about 15 MB of generated code and model data); this script is the pin.

    python scripts/t2x_envision/fetch_ocr_vendor.py --out <deploy tree>      # writes <deploy tree>/envision-assistant-ocr/
    python scripts/t2x_envision/fetch_ocr_vendor.py --check <folder>         # verifies a folder already fetched

Each file is taken from an exact npm package version with `npm pack` and must match its SHA-256 below; a mismatch
stops the run and leaves no output folder. Licences: tesseract.js and tesseract.js-core Apache-2.0; the English
model (tessdata_best, integer) Apache-2.0.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

FOLDER = "envision-assistant-ocr"
# (npm package, version, path inside the tarball, file name served, sha256)
FILES = (
    ("tesseract.js", "7.0.0", "package/dist/tesseract.min.js", "tesseract.min.js", "000c27d9cd0def655f77b36c72a389c0ab13793aa31cb4d7aab56d09c0afbc7e"),
    ("tesseract.js", "7.0.0", "package/dist/worker.min.js", "worker.min.js", "576b7df7e3393e137e51849357c9adb53fe7ac1bb69bfa06cf3d61520f182c6d"),
    ("tesseract.js-core", "7.0.0", "package/tesseract-core-relaxedsimd-lstm.wasm.js", "tesseract-core-relaxedsimd-lstm.wasm.js", "861a536cf9ef8e63cb644d57bab39c388f37f7d6b6f60024b741c5f6b39a59b3"),
    ("tesseract.js-core", "7.0.0", "package/tesseract-core-simd-lstm.wasm.js", "tesseract-core-simd-lstm.wasm.js", "c58b46a4c796c0b8afccf77591d5b875b6896b45d402bbce8caa6f5362447b38"),
    ("tesseract.js-core", "7.0.0", "package/tesseract-core-lstm.wasm.js", "tesseract-core-lstm.wasm.js", "eef5f8b2f8e20e150680b20adaec4a60babafee3adbe8a94583c81fee46e8680"),
    ("@tesseract.js-data/eng", "1.0.0", "package/4.0.0_best_int/eng.traineddata.gz", "eng.traineddata.gz", "45b4cb346724ac1774f1c36f42f182b887bcdb28ebe63e6fff90ac41f3fcff91"),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check(folder: Path) -> list[str]:
    """Problems with a fetched folder: a missing file, a wrong hash, or a file that is not on the list."""
    problems = []
    wanted = {name: digest for _, _, _, name, digest in FILES}
    for name, digest in wanted.items():
        path = folder / name
        if not path.is_file():
            problems.append(f"missing: {name}")
        elif sha256(path) != digest:
            problems.append(f"wrong sha256: {name}")
    if folder.is_dir():
        for path in folder.iterdir():
            if path.name not in wanted and path.name != "MANIFEST.json":
                problems.append(f"not on the list: {path.name}")
    return problems


def npm_pack(spec: str, into: Path) -> Path:
    """Download one exact package version as a tarball. Returns the tarball path."""
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if not npm:
        raise SystemExit("npm is not on PATH")
    done = subprocess.run([npm, "pack", spec, "--pack-destination", str(into), "--json"], capture_output=True, text=True, encoding="utf-8", timeout=600)
    if done.returncode != 0:
        raise SystemExit(f"npm pack {spec} failed: exit {done.returncode}")
    try:
        name = json.loads(done.stdout)[0]["filename"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise SystemExit(f"npm pack {spec}: unexpected output") from exc
    tarball = into / Path(name).name
    if not tarball.is_file():
        raise SystemExit(f"npm pack {spec}: tarball not found")
    return tarball


def fetch(out: Path) -> Path:
    target = out / FOLDER
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        staged = work / FOLDER
        staged.mkdir()
        tarballs: dict[str, Path] = {}
        for package, version, member, name, digest in FILES:
            spec = f"{package}@{version}"
            if spec not in tarballs:
                tarballs[spec] = npm_pack(spec, work)
            with tarfile.open(tarballs[spec], "r:gz") as tar:
                source = tar.extractfile(member)
                if source is None:
                    raise SystemExit(f"{spec}: {member} is not in the package")
                (staged / name).write_bytes(source.read())
            if sha256(staged / name) != digest:
                raise SystemExit(f"{spec}: {name} does not match its pinned sha256; nothing written")
        manifest = [{"package": p, "version": v, "file": n, "sha256": d} for p, v, _, n, d in FILES]
        (staged / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
        # Publish beside the destination, verify the copy, then swap: an interrupted or short copy never leaves a
        # half-filled folder under the served name (the plugin switches photo text on when it sees tesseract.min.js).
        out.mkdir(parents=True, exist_ok=True)
        incoming = out / (FOLDER + ".incoming")
        previous = out / (FOLDER + ".previous")
        for stale in (incoming, previous):
            if stale.exists():
                shutil.rmtree(stale)
        try:
            shutil.copytree(staged, incoming)
            problems = check(incoming)
            if problems:
                raise SystemExit("copy failed verification: " + "; ".join(problems))
            if target.exists():
                target.rename(previous)
            try:
                incoming.rename(target)
            except OSError:
                if previous.exists():
                    previous.rename(target)   # put the old installation back
                raise
        finally:
            if incoming.exists():
                shutil.rmtree(incoming)
        if previous.exists():
            shutil.rmtree(previous)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="deploy tree to write envision-assistant-ocr/ into")
    parser.add_argument("--check", type=Path, help="verify a folder already fetched")
    args = parser.parse_args()
    if bool(args.out) == bool(args.check):
        parser.error("give exactly one of --out or --check")
    folder = args.check if args.check else fetch(args.out)
    problems = check(folder)
    total = sum((folder / name).stat().st_size for _, _, _, name, _ in FILES if (folder / name).is_file())
    print(json.dumps({"folder": str(folder), "files": len(FILES), "bytes": total, "problems": problems, "verdict": "PASS" if not problems else "FAIL"}))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
