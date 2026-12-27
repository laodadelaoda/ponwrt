#!/usr/bin/env python3
"""Apply the PonWrt hardware-support ownership backport to the packages feed."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1] / "feeds" / "packages"

CHANGES = {
    "libs/alsa-lib/Makefile": [
        ("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1),
        ("DEPENDS:=@AUDIO_SUPPORT +kmod-sound-core", "DEPENDS:=audio-support +kmod-sound-core", 1),
    ],
    "sound/mpd/Makefile": [
        ("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1),
        ("CONFIG_AUDIO_SUPPORT", "CONFIG_PACKAGE_audio-support", 4),
        ("+AUDIO_SUPPORT:", "+PACKAGE_audio-support:", 2),
    ],
    "sound/shairport-sync/Makefile": [
        ("PKG_RELEASE:=2\n", "PKG_RELEASE:=3\n", 1),
        ("DEPENDS:=@AUDIO_SUPPORT +libpthread", "DEPENDS:=audio-support +libpthread", 1),
    ],
    "libs/libdrm/Makefile": [
        ("PKG_RELEASE:=2\n", "PKG_RELEASE:=3\n", 1),
        ("  URL:=https://dri.freedesktop.org/\nendef",
         "  URL:=https://dri.freedesktop.org/\n  DEPENDS:=video-support\nendef", 1),
    ],
    "libs/libevdev/Makefile": [
        ("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1),
        ("  URL:=https://www.freedesktop.org/wiki/Software/libevdev/\nendef",
         "  URL:=https://www.freedesktop.org/wiki/Software/libevdev/\n  DEPENDS:=input-support\nendef", 1),
    ],
    "utils/sane-backends/Makefile": [
        ("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1),
        ("  DEPENDS:=+libsane\n  TITLE+= (network daemon)",
         "  DEPENDS:=scanner-support +libsane\n  TITLE+= (network daemon)", 1),
        ("  USERID:=saned:scanner\n", "  USERID:=saned:scanner=47\n", 1),
    ],
    "multimedia/tvheadend/Makefile": [
        ("PKG_RELEASE:=1\n", "PKG_RELEASE:=2\n", 1),
        ("  USERID:=tvheadend:dvb\n", "  USERID:=tvheadend:dvb=49\n", 1),
        ("  DEPENDS:= \\\n\t+librt \\", "  DEPENDS:= \\\n\tdvb-support \\\n\t+librt \\", 1),
    ],
    "net/p910nd/Makefile": [
        ("PKG_RELEASE:=14\n", "PKG_RELEASE:=15\n", 1),
        ("  URL:=http://p910nd.sourceforge.net\n  USERID:=",
         "  URL:=http://p910nd.sourceforge.net\n  DEPENDS:=printer-support\n  USERID:=", 1),
    ],
}

def transform(path, original, replacements):
    updated = original
    for old, new, expected in replacements:
        old_count = updated.count(old)
        new_count = updated.count(new)
        if old_count == expected and new_count == 0:
            updated = updated.replace(old, new)
        elif old_count == 0 and new_count == expected:
            continue
        else:
            raise RuntimeError(
                f"{path}: expected {expected} occurrence(s) of {old!r}, "
                f"found old={old_count}, new={new_count}"
            )
    return updated

def main():
    pending = []
    for relative, replacements in CHANGES.items():
        path = ROOT / relative
        if not path.is_file():
            raise SystemExit(f"Missing packages feed file: {path}")
        original = path.read_text()
        updated = transform(relative, original, replacements)
        if updated != original:
            pending.append((path, updated))

    for path, updated in pending:
        path.write_text(updated)
        print(f"Updated {path.relative_to(ROOT)}")
    if not pending:
        print("Hardware-support package ownership changes are already present.")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"hardware-support feed adjustment failed: {error}", file=sys.stderr)
        raise SystemExit(1)
