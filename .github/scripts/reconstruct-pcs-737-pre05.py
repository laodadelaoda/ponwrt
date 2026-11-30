#!/usr/bin/env python3
"""Snapshot the real Linux source after PCS 737-04 and strictly replay 737-05..10.

The workflow defers PCS patches 737-05..10 while running make target/linux/prepare.
The snapshot is therefore the actual build-system result after all earlier
patches, including 737-01..04. Replay is performed in the isolated snapshot;
only after every patch passes exact replay are the resulting files copied back
to the build tree. A failed replay cannot leave a partially patched build tree.
"""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess

PATCH_DIR = Path("target/linux/generic/pending-6.18")
BUILD_ROOT = Path("build_dir")
OUT = Path("pcs-737-pre05-source")
PREFIXES = [f"737-{i:02d}" for i in range(5, 11)]

trees = list(BUILD_ROOT.glob("target-*/linux-airoha_an7581/linux-6.18.65"))
if len(trees) != 1:
    raise SystemExit(f"Expected one Linux 6.18.65 source tree, found: {trees}")
source = trees[0]

makefile = (source / "Makefile").read_text(encoding="utf-8")
for key, expected in (("VERSION", "6"), ("PATCHLEVEL", "18"), ("SUBLEVEL", "65")):
    match = re.search(rf"^{key}\\s*=\\s*(\\d+)\\s*$", makefile, re.M)
    if not match or match.group(1) != expected:
        raise SystemExit(f"Kernel source version mismatch: expected {key}={expected}")

patches = []
for prefix in PREFIXES:
    matches = sorted(PATCH_DIR.glob(prefix + "-*.patch"))
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one {prefix} patch, found: {[p.name for p in matches]}")
    patches.append(matches[0])

paths = set()
for patch in patches:
    patch_text = patch.read_text(encoding="utf-8")
    paths.update(re.findall(r"^--- a/(.+)$", patch_text, re.M))
if not paths:
    raise SystemExit("No source paths found in PCS patches 737-05..10")

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)

for rel in sorted(paths):
    src = source / rel
    if not src.is_file():
        raise SystemExit(f"Missing pre-737-05 source file: {src}")
    dst = OUT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

manifest = []
for rel in sorted(paths):
    digest = sha256((OUT / rel).read_bytes()).hexdigest()
    manifest.append(f"{digest}  {rel}")
(OUT / "SOURCE-SHA256SUMS").write_text("\\n".join(manifest) + "\\n")
(OUT / "SOURCE-STATE.txt").write_text(
    "Linux source: 6.18.65\\n"
    "Exact state: after the complete build-system patch queue through 737-04; before 737-05\\n"
    "Method: defer 737-05..10 during make target/linux/prepare; snapshot untouched source files\\n"
    "Strict replay: isolated snapshot; successful result copied to build tree only after all six patches pass\\n"
)

print("PCS pre-737-05 source snapshot:")
for rel in sorted(paths):
    print(f"  {rel}")

for patch in patches:
    cmd = ["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(patch.resolve())]
    result = subprocess.run(cmd, cwd=OUT, text=True, capture_output=True)
    output = result.stdout + result.stderr
    print(f"STRICT REPLAY: {patch.name}")
    if output:
        print(output, end="" if output.endswith("\\n") else "\\n")
    if result.returncode:
        raise SystemExit(f"Strict replay failed for {patch.name} (exit {result.returncode})")
    if re.search(r"\\boffset\\s+-?\\d+\\s+lines?\\b|\\bwith fuzz\\b", output, re.I):
        raise SystemExit(f"Non-exact hunk placement detected in {patch.name}")
    rejects = list(OUT.rglob("*.rej"))
    if rejects:
        raise SystemExit(f"Reject files after {patch.name}: {rejects}")

# Commit the fully validated patch result to the real prepared kernel tree.
for rel in sorted(paths):
    dst = source / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT / rel, dst)

print("PASS: PCS 737-05..737-10 replayed with zero fuzz, zero offset, and zero rejects.")
print("PASS: validated result copied into the prepared Linux build tree.")
