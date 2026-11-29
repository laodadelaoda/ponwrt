import re
from pathlib import Path

patch_dir = Path("target/linux/airoha/patches-6.18")
expected = sorted(p.name for p in patch_dir.glob("*.patch"))
if not expected:
    raise SystemExit("No Airoha 6.18 target patches found")

lines = Path("linux-patch-replay.log").read_text(errors="replace").splitlines()
sections, order, active = {}, [], None
applying = re.compile(r"^Applying .*?/target/linux/airoha/patches-6\.18/([^/\s]+\.patch)(?:\s|$)")
for line in lines:
    match = applying.search(line)
    if match:
        active = match.group(1)
        order.append(active)
        sections.setdefault(active, []).append(line)
        continue
    if active:
        sections[active].append(line)

missing = [name for name in expected if name not in sections]
unexpected = [name for name in order if name not in expected]
duplicates = [name for name in expected if order.count(name) != 1]
if missing or unexpected or duplicates:
    raise SystemExit(
        f"Airoha patch application mismatch: missing={missing}, "
        f"unexpected={unexpected}, duplicates={duplicates}, order={order}"
    )

bad = re.compile(
    r"with fuzz|offset\s+-?\d+\s+lines?|FAILED|malformed patch|"
    r"Reversed \(or previously applied\)|can't find file to patch|"
    r"unexpected end of file",
    re.I,
)
errors = []
for name in expected:
    body = sections[name]
    if not any("patching file " in line for line in body):
        errors.append(f"{name}: no patching-file confirmation")
    errors.extend(f"{name}: {line}" for line in body if bad.search(line))
if errors:
    raise SystemExit(
        "Airoha patch replay failed zero-fuzz/zero-offset gate:\n"
        + "\n".join(errors)
    )

print(
    f"PASS: all {len(expected)} Airoha target patches applied once, "
    "zero fuzz/offset/reject."
)
print(
    "902 SkyHigh patch included: "
    f"{'902-mtd-spinand-skyhigh-s35ml02-ready-confirm.patch' in expected}"
)
