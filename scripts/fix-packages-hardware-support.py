#!/usr/bin/env python3
"""Remove feed-owned numeric groups already provided by PonWrt hardware-support."""
from pathlib import Path
import os
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_MAKEFILE = ROOT / "package" / "system" / "hardware-support" / "Makefile"
FEED_ROOT = ROOT / "package" / "feeds"

USERID_LINE = re.compile(r"^([ \t]*USERID\s*:=)(.*)$")
GROUP_ENTRY = re.compile(r"^\s*([A-Za-z0-9_-]+)=\d+\s*$")
GROUP_DECLARATION = re.compile(r"(?:^|[:\s])([A-Za-z0-9_-]+)=\d+")


def hardware_group_ids():
    if not SYSTEM_MAKEFILE.is_file():
        raise RuntimeError(f"Missing hardware-support Makefile: {SYSTEM_MAKEFILE}")

    groups = set()
    for line in SYSTEM_MAKEFILE.read_text().splitlines():
        if "USERID" in line:
            groups.update(GROUP_DECLARATION.findall(line))

    if not groups:
        raise RuntimeError("No numeric USERID groups found in hardware-support Makefile")
    return groups


def remove_owned_groups(value, owned_groups):
    # USERID uses the first colon-delimited field for the user and the
    # following fields for groups. A group may be written as "name" or
    # "name=gid"; remove owned groups in either form, never the user field.
    fields = value.split(":")
    kept_fields = fields[:1]

    for field in fields[1:]:
        entries = [
            entry for entry in re.split(r"[,\\s]+", field.strip())
            if entry
        ]
        kept_entries = []
        for entry in entries:
            match = re.fullmatch(r"([A-Za-z0-9_-]+)(?:=\\d+)?", entry)
            if match and match.group(1) in owned_groups:
                continue
            kept_entries.append(entry)

        if kept_entries:
            kept_fields.append(" ".join(kept_entries))

    return ":".join(kept_fields).rstrip(":")


def main():
    if not FEED_ROOT.is_dir():
        raise RuntimeError(f"Missing installed package feeds: {FEED_ROOT}")

    owned_groups = hardware_group_ids()
    changed_files = 0

    # Installed feed directories under package/feeds are symlinks. Path.rglob()
    # does not recurse into them, so walk them explicitly and avoid symlink loops.
    seen_dirs = set()
    for current_root, dirnames, filenames in os.walk(FEED_ROOT, followlinks=True):
        real_root = os.path.realpath(current_root)
        if real_root in seen_dirs:
            dirnames[:] = []
            continue
        seen_dirs.add(real_root)
        dirnames[:] = [
            dirname for dirname in dirnames
            if os.path.realpath(os.path.join(current_root, dirname)) not in seen_dirs
        ]
        for filename in filenames:
            if filename != "Makefile":
                continue
            makefile = Path(current_root) / filename
            original = makefile.read_text()
            updated_lines = []
            changed = False

            for line in original.splitlines(keepends=True):
                body = line.rstrip("\r\n")
                match = USERID_LINE.match(body)
                if not match:
                    updated_lines.append(line)
                    continue

                prefix, value = match.groups()
                updated = prefix + remove_owned_groups(value, owned_groups)
                if line.endswith("\r\n"):
                    updated += "\r\n"
                elif line.endswith("\n"):
                    updated += "\n"

                if updated != line:
                    changed = True
                updated_lines.append(updated)

            if changed:
                makefile.write_text("".join(updated_lines))
                changed_files += 1
                print(f"Adjusted {makefile.relative_to(ROOT)}")

    print(
        f"Hardware-support ownership: {len(owned_groups)} groups checked; "
        f"{changed_files} feed Makefile(s) adjusted."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"hardware-support feed adjustment failed: {error}", file=sys.stderr)
        raise SystemExit(1)
