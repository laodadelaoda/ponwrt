# PonWrt TP-Link AC (TPAC)

Optional OpenWrt package port of [janlay/tpac](https://github.com/janlay/tpac).

## Scope

- Reuses upstream CAPWAP, DTLS, AP discovery/adoption, WLAN profile and station tracking modules.
- Runs as a standalone Python daemon supervised by procd; no Home Assistant runtime.
- LuCI provides AP discovery/adoption, status, client list, reboot/release, and a basic dual-band WPA2-PSK profile.
- The AC service is disabled by default.
- Does not change DHCP, firewall, VLAN or wireless settings automatically.
- AP firmware upgrade, WPA3/open WLAN, advanced roaming policy and Mesh topology/backhaul control are not included.

## Build

After updating and installing feeds:

```sh
make package/tpac/compile V=s
```

The generated APKs are under `bin/packages/<arch>/base/` or the configured package output directory.

## Install and enable

Install `tpac` and `luci-app-tpac`, then configure:

```sh
uci set tpac.main.enabled='1'
uci set tpac.main.interface='br-lan'
uci set tpac.main.port='5246'
uci commit tpac
/etc/init.d/tpac enable
/etc/init.d/tpac restart
```

The controller listens on UDP 5246. AP discovery still depends on the AP's discovery mechanism; configure DHCP Option 138 or the AP's AC address as appropriate. This package deliberately does not alter dnsmasq/DHCP settings.

The AC certificate and controller state (adopted APs, profiles and station history) persist under `/etc/tpac/`. To reduce NAND writes, the OpenWrt adapter keeps the event journal in `/tmp`, saves periodic state every 30 minutes, and saves changed AP identity metadata only.

## Notes

The initial profile form creates one WPA2-PSK SSID on 2.4 GHz and 5 GHz, with an optional VLAN ID, and assigns it to all adopted APs. It is an initial integration interface, not a complete replacement for every feature of the TP-Link hardware AC.

Upstream TPAC is pinned to commit `fb8412af2a0eb1c60a5c99122a6b9045d17a08bb` (version `26.12.31-1034`). The storage adapter replaces the Home Assistant atomic-write helper with a local atomic file write; the remaining protocol modules are taken from upstream.
