"""Package the reviewed payment sources unchanged into an installable WP plugin."""
from __future__ import annotations

import hashlib
import json
import pathlib
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
SOURCE = HERE.parent
PIN = REPO / "config" / "s3_protected_file_hashes.json"
DEST = REPO / "dist" / "exsel-payment-bridge-0.1.0.zip"
FILES = (
    "ff-amz-money.php",
    "ff-amz-pod.php",
    "ff-amz-prepaid.php",
    "ff-amz-checkout-policy.php",
    "ff-amz-country-policy.php",
    "ff-amz-verify.php",
    "ff-amz-payment-presentation.php",
)


def build() -> pathlib.Path:
    pins = json.loads(PIN.read_text(encoding="utf-8"))["files"]
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(DEST, "w", zipfile.ZIP_DEFLATED) as package:
        package.write(HERE / "exsel-payment-bridge.php", "exsel-payment-bridge/exsel-payment-bridge.php")
        for name in FILES:
            source = SOURCE / name
            data = source.read_bytes()
            pinned = pins.get(f"roadmap/phase2/amazon_own/{name}")
            if pinned and hashlib.sha256(data).hexdigest() != pinned["sha256"]:
                raise ValueError(f"Reviewed source hash changed: {name}")
            package.writestr(f"exsel-payment-bridge/module/{name}", data)
    with zipfile.ZipFile(DEST) as package:
        for name in FILES:
            if package.read(f"exsel-payment-bridge/module/{name}") != (SOURCE / name).read_bytes():
                raise ValueError(f"Packaged source mismatch: {name}")
    return DEST


if __name__ == "__main__":
    print(build())
