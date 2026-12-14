#!/usr/bin/env python3
"""Build deterministic install packages into theme-family/dist/ (parent, 8 children, bridge
plugin), per-site kits (manifest + wp-config example) and SHA256SUMS. --all builds everything."""
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import packaging as pk  # noqa: E402


def main():
    dist = pk.ROOT / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    (dist / "kits").mkdir(parents=True)
    sums = {}
    for name, (src, root) in pk.packages().items():
        data = pk.zip_tree(src, root)
        (dist / name).write_bytes(data)
        sums[name] = pk.sha256(data)
    lines = []
    for sid, p in pk.profiles().items():
        kdir = dist / "kits" / sid
        kdir.mkdir()
        for fname, data in pk.kit(sid, p, sums).items():
            (kdir / fname).write_bytes(data)
            lines.append("%s  kits/%s/%s" % (pk.sha256(data), sid, fname))
    lines = ["%s  %s" % (sums[n], n) for n in sorted(sums)] + sorted(lines, key=lambda l: l.split("  ")[1])
    (dist / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for n in sorted(sums):
        print("%s  %s (%d bytes)" % (sums[n][:16], n, (dist / n).stat().st_size))
    print("kits: %d; SHA256SUMS written" % len(pk.SITES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
