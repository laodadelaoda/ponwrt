#!/usr/bin/env python3
"""Reconstruct the exact Linux source state after PCS 737-04.

The normal prepare target applies the complete patch stack. This diagnostic
copies every file touched by PCS 737-05..10 into an isolated tree, then
reverses those patches in strict reverse order. git apply is deliberately
used without fuzz/offset heuristics: reconstruction aborts on any mismatch.
"""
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

reverse_patches = [p for p in PATCHES if p.name[:6] in {f"737-{i:02d}" for i in range(5, 11)}]
reverse_patches.sort(key=lambda p: int(p.name[:6].split("-")[1]), reverse=True)
paths = set()
for patch in reverse_patches:
    text = patch.read_text(errors="strict")
    paths.update(re.findall(r"^--- a/(.+)$", text, re.M))
if not paths:
    raise SystemExit("No source paths found in PCS patches 737-05..10")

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

    for patch in reverse_patches:
        cmd = ["git", "apply", "--reverse", "--check", str(patch.resolve())]
        checked = subprocess.run(cmd, cwd=root, text=True, capture_output=True)
        if checked.returncode:
            raise SystemExit(
                f"Exact reverse-check failed for {patch.name}:\n"
                + checked.stdout + checked.stderr
            )
        applied = subprocess.run(
            ["git", "apply", "--reverse", str(patch.resolve())],
            cwd=root, text=True, capture_output=True
        )
        if applied.returncode:
            raise SystemExit(
                f"Exact reverse-apply failed for {patch.name}:\n"
                + applied.stdout + applied.stderr
            )
        print(f"REVERSED EXACTLY: {patch.name}")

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
    "Reconstruction: reverse 737-10..737-05 using git apply --reverse --check\n"
    "Fuzz: disabled (git apply exact-context semantics)\n"
    "Offset: disabled (git apply exact-context semantics)\n"
    + "\n".join(f"Reversed: {p.name}" for p in reverse_patches)
    + "\n"
)
print(f"PASS: exact pre-737-05 source snapshot written to {OUT}")
