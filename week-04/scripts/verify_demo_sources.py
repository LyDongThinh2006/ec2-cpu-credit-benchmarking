#!/usr/bin/env python3
"""Verify exact CSV and embedded PNG bytes; never rewrite approved evidence."""
import base64
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
APPROVED = "7c4ccb8e8614769042bc809983961c9758dff0b0"
CSV_NAMES = ("variability.csv", "per-run.csv", "aligned-cloudwatch.csv")
IMAGES = {"04-cpu-utilization.png": "cpu", "02-credit-balance.png": "balance",
          "03-credit-usage.png": "usage"}
COMPARISON = pathlib.Path("evidence/week-03/rebenchmark/comparison")
PREFIX = "data:image/png;base64,"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(root, relative_path):
    """Return approved commit bytes, or None when unavailable."""
    try:
        p = subprocess.run(
            ["git", "-C", str(root), "show", f"{APPROVED}:{relative_path.as_posix()}"],
            capture_output=True, timeout=15, check=False)
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def verify(root=ROOT):
    try:
        manifest = json.loads((root / "week-04/data/source-sha256.json").read_text())
        if set(manifest) != set(CSV_NAMES) | set(IMAGES):
            raise ValueError("Manifest thiếu hoặc thừa tệp")
        html = (root / "week-04/demo.html").read_text(encoding="utf-8")
        marker = "const SOURCE="
        if html.count(marker) != 1:
            raise ValueError("Không tìm thấy SOURCE duy nhất trong demo")
        source, _ = json.JSONDecoder().raw_decode(html.split(marker, 1)[1].lstrip())
        image_assets = source["images"]
        if set(image_assets) != set(IMAGES.values()):
            raise ValueError("Danh mục ảnh nhúng không khớp")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"FAIL: {exc}")
        return False

    ok = True
    for name in CSV_NAMES:
        file = root / COMPARISON / name
        same = file.is_file() and sha(file.read_bytes()) == manifest[name]
        print("OK" if same else "MISMATCH", name)
        ok &= same

    for name, key in IMAGES.items():
        uri = image_assets[key]
        same = False
        try:
            if isinstance(uri, str) and uri.startswith(PREFIX):
                image = base64.b64decode(uri[len(PREFIX):], validate=True)
                same = image.startswith(b"\x89PNG\r\n\x1a\n") and sha(image) == manifest[name]
        except (ValueError, TypeError):
            pass
        print("OK DEMO PNG" if same else "MISMATCH DEMO PNG", name)
        ok &= same

        relative = COMPARISON / name
        file = root / relative
        if not file.is_file():
            print("MISSING REPO PNG", name)
            ok = False
            continue
        raw = file.read_bytes()
        if sha(raw) == manifest[name]:
            print("OK REPO PNG (khớp bản ZIP nguồn)", name)
        elif git_blob(root, relative) == raw:
            # This is NOT equality to the archive manifest. Only the repo file
            # matches the immutable, supervisor-reviewed commit.
            print("NOTE REPO PNG: khớp commit 7c4ccb8, khác byte bản ZIP nguồn", name)
        else:
            print("MISMATCH REPO PNG: không khớp bản ZIP nguồn hoặc commit 7c4ccb8", name)
            ok = False

    print("PASS: 3 CSV + 3 ảnh nhúng demo; ảnh repo đã đối chiếu" if ok
          else "FAIL: kiểm tra dữ liệu gốc; không sửa số liệu hoặc hash")
    return ok


if __name__ == "__main__":
    sys.exit(0 if verify() else 1)
