#!/usr/bin/env python3
"""Reconstruct the Linux source state after PCS 737-04.

The normal prepare target applies the complete patch stack. This diagnostic
copies every file touched by PCS 737-05..10 into an isolated tree, reverses
those patches in reverse order, snapshots the pre-737-05 state, then reapplies
the patches and requires a byte-identical round trip to the prepared source.
Reverse application may report offsets/fuzz because 737-05 is the patch under
investigation; the round-trip hash check prevents an unverified reconstruction
from being accepted as source evidence.
"""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PATCH_DIR = Path("target/linux/generic/pending-6.18")
BUILD_ROOT = Path("build_dir")
OUT = Path("pcs-737-pre05-source")
PATCHES = sorted(PATCH_DIR.glob("737-*.patch"))
expected = [f"737-{i:02d}" for i in range(1, 11)]
found = {p.name[:6] for p in PATCHES}
missing = [x for x in expected if x not in found]
if missing:
    raise SystemExit(f"Missing PCS patches: {missing}")

kernel_trees = list(BUILD_ROOT.glob("target-*/linux-airoha_an7581/linux-6.18.65"))
if len(kernel_trees) != 1:
    raise SystemExit(f"Expected one prepared Linux 6.18.65 tree, found {kernel_trees}")
source = kernel_trees[0]

series = [p for p in PATCHES if p.name[:6] in {f"737-{i:02d}" for i in range(5, 11)}]
series.sort(key=lambda p: int(p.name[:6].split("-")[1]))
reverse_series = list(reversed(series))
paths = set()
for patch in series:
    patch_text = patch.read_text(errors="strict")
    paths.update(re.findall(r"^--- a/(.+)$", patch_text, re.M))
if not paths:
    raise SystemExit("No source paths found in PCS patches 737-05..10")

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
with tempfile.TemporaryDirectory(prefix="pcs-737-pre05-") as tmp:
    root = Path(tmp)
    for rel in sorted(paths):
        src = source / rel
        if not src.is_file():
            raise SystemExit(f"Missing patched source file: {src}")
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    before_hashes = {rel: digest(root / rel) for rel in paths}

    for patch in reverse_series:
        result = subprocess.run(
            ["patch", "--batch", "--silent", "--fuzz=2", "-R", "-p1", "-i", str(patch.resolve())],
            cwd=root, text=True, capture_output=True
        )
        if result.returncode:
            raise SystemExit(
                f"Reverse reconstruction failed for {patch.name}:\n"
                + result.stdout + result.stderr
            )
        print(f"REVERSED: {patch.name}\n{result.stdout}{result.stderr}")

    wanted = [
        "drivers/net/phy/phylink.c",
        "drivers/net/pcs/pcs.c",
        "include/linux/pcs/pcs.h",
        "include/linux/phylink.h",
    ]
    for rel in wanted:
        src = root / rel
        if src.exists():
            dst = OUT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    (OUT / "SOURCE-STATE.txt").write_text(
        "Linux: 6.18.65\n"
        "State: after 737-01..737-04, before 737-05\n"
        "Reconstruction: reverse 737-10..737-05 in isolated copy\n"
        "Verification: forward reapply 737-05..737-10 and compare every touched file SHA256\n"
        + "\n".join(f"Reversed: {p.name}" for p in reverse_series)
        + "\n"
    )

    for patch in series:
        result = subprocess.run(
            ["patch", "--batch", "--silent", "--fuzz=2", "-p1", "-i", str(patch.resolve())],
            cwd=root, text=True, capture_output=True
        )
        if result.returncode:
            raise SystemExit(
                f"Round-trip reapply failed for {patch.name}:\n"
                + result.stdout + result.stderr
            )
        print(f"REAPPLIED: {patch.name}\n{result.stdout}{result.stderr}")

    mismatches = [
        rel for rel, expected_hash in before_hashes.items()
        if digest(root / rel) != expected_hash
    ]
    if mismatches:
        raise SystemExit(f"Round-trip source mismatch after reapplying PCS patches: {mismatches}")

(OUT / "SOURCE-STATE.txt").write_text(
    (OUT / "SOURCE-STATE.txt").read_text()
    + "Round-trip: PASS (all touched files byte-identical to prepared source)\n"
)
print(f"PASS: verified exact pre-737-05 source snapshot written to {OUT}")
