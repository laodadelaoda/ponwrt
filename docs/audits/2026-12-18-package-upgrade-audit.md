# PonWrt package upgrade audit — 2026-12-18

Scope: `laodadelaoda/ponwrt`, branch `security/ppp-2.5.5-mbedtls-3.6.8-replay`, commit `99555151b95f90631b043ddd31e7ba8e67c58e66`.

This is an interim audit record, not a declaration that the full package inventory is complete. No Full Build or device validation is implied.

## 1. Build inputs and package selection

The Nokia build workflow performs:

1. `scripts/feeds update -a`
2. `scripts/feeds install -a`
3. Copies `configs/an7581.config` to `.config`
4. Appends `configs/nokia_xg-040g-md-ubi.config`
5. Runs `make defconfig`

The config pair contains 209 distinct `CONFIG_PACKAGE_*=y` selections before dependency expansion. This is not the final resolved package manifest: `make defconfig` may add dependencies, and module selections (`=m`) are separate.

Feed snapshots observed during this audit:

| Feed | Commit |
|---|---|
| immortalwrt/packages | `1b1c520da8b5249c6c902e42bf6685c21c5e4d55` |
| immortalwrt/luci | `5ee584a3bab1e8766c1adc9e0aae260ee766584d` |
| openwrt/routing | `ea8633da9c461a9bdc62a0323439d31180762e03` |
| openwrt/telephony | `06feffc2c154993f555b43756ef7db6dd7e58225` |
| openwrt/video | `55ed35b106afe87ce287fc5362509460d395a80f` |

The ordinary feeds in `feeds.conf.default` track moving branches and are not pinned. The two PON feeds are pinned to explicit user-fork commits:

- `pon_userspace`: `20943fde948b4a49fe00e3edb4f35f8144008d66`
- `pon_drivers`: `e4a43262a7dbf9abe269e5661e81dc302a37d822`

For reproducible future audits, record the feed commit IDs used by each CI run. Do not silently change feed sources or pinning policy as part of a package version update.

A preliminary direct-name intersection found selected packages from the ordinary feeds including `netifd`, `rpcd`, `ubus`, `uci`, `ucode`, `libnetfilter-cthelper`, `libnetfilter-cttimeout`, `libnetfilter-queue`, `cgi-io`, `iperf3`, `ppp`, and `i2c-tools`; selected LuCI feed components include `luci`, `luci-base`, `luci-mod-network`, `luci-mod-status`, `luci-mod-system`, `luci-app-firewall`, `luci-app-package-manager`, `luci-theme-argon`, and `luci-theme-bootstrap`. This is a preliminary match, not a complete dependency-expanded feed inventory.

## 2. Priority package status

Already present on this branch:

- PPP 2.5.5
- mbedTLS 3.6.8

The branch's patch replay workflow passed in GitHub Actions run 50208772520 (commit `99555151b95f90631b043ddd31e7ba8e67c58e66`). That run covered the PPP, mbedTLS, netifd, firewall4, and procd patch series only.

Previously updated core packages also include BusyBox 1.38.0-r7, dnsmasq 2.93-r21, Dropbear 2026.95-r1, ubus, ubox, libubox, netifd, firewall4, and procd. Their versions and local patches still need to be covered by the expanded replay matrix before this audit is considered complete.

## 3. PON / AN7581 compatibility boundary

The PON feed pins match the current user-fork branch tips observed during this audit. The userspace repository identifies:

- `airoha-pond` / `airoha-pon-daemons`: version 0.3.0, Makefile release 3
- `airoha-ponctl`: version 0.2.0
- `airoha-pon-debug`: version 0.1.0

The driver feed contains:

- `airoha-xpon`: kernel package release 70
- `airoha-pon-frontends`: kernel package release 13

The driver Makefiles show a direct dependency chain: `airoha-xpon` depends on `kmod-airoha-pon-frontend`; the userspace PON daemon depends on `kmod-airoha-xpon` and `ip-full`. The AN7581 kernel patch series provides the matching Ethernet/PON interfaces, including patch 922 (PON data/control paths), patch 925 (PON PPE flow metadata), and patch 924 (NPU mailbox coherent DMA).

This means the PON driver feed, AN7581 kernel patch series, and userspace daemon must be treated as a coordinated set. Do not update one independently based only on its own repository's latest commit.

The build config selects the Airoha EN7581 NPU firmware. The firmware package is part of `linux-firmware` 20261124-r4 and installs opaque binary firmware files. EN8811H firmware is also provided from this firmware package. Treat these blobs as closed firmware inputs: require file-level hashes and platform-specific validation before changing them.

The Airoha Trusted Firmware-A package separately fetches an Airoha ATF source snapshot and its own mbedTLS 3.4.1 source revision. This is independent of the system mbedTLS 3.6.8 package. Do not change ATF, U-Boot, Preloader, FIP, or their nested cryptographic dependencies in this package audit.

## 4. Preliminary decisions

| Area | Decision | Reason |
|---|---|---|
| PPP 2.5.5 | Keep on audit branch | Security/bug-fix update; PPPoE is the device WAN path |
| mbedTLS 3.6.8 | Keep on audit branch | Security update; ATF's private mbedTLS 3.4.1 input remains separate |
| Ordinary feed packages | Continue per-package review | Need dependency-expanded manifest and package-specific source/ABI comparison |
| PON userspace + drivers | Keep exact pinned commits | Must remain paired with AN7581 kernel APIs |
| NPU / EN8811H firmware blobs | No version change yet | Opaque binary inputs; require per-file hash and runtime evidence |
| Linux 6.18 / Airoha kernel patches | No update in this pass | High coupling to PPE, QDMA, NPU and PON interfaces |
| ATF / U-Boot / Preloader / FIP | Out of scope; unchanged | Explicit boot-chain preservation constraint |

## 5. Remaining work

- Produce the dependency-expanded package manifest from the exact Nokia `.config` after feeds are checked out at recorded commits and `make defconfig` completes.
- Compare every selected package Makefile and source revision against the corresponding feed/upstream, including package-level patch directories.
- Check CVEs and security advisories against the exact selected source versions, not just package version strings.
- Record ABI/SONAME changes and reverse dependencies for libraries and kernel modules.
- Expand patch replay to every selected package that carries local patches. Keep zero-fuzz and zero-offset requirements; do not infer success from hunk text matching alone.
- Run Full Build only after the selected-package replay matrix passes.
- Keep build success separate from Nokia XG-040G-MD runtime validation.

No firmware build, boot-chain change, upstream submission, or device validation was performed for this audit record.
