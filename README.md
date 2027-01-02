# PonWrt TP-Link AC (TPAC)

This branch adds an optional OpenWrt package port of [janlay/tpac](https://github.com/janlay/tpac).

## Scope

- Reuses the upstream CAPWAP, DTLS, AP discovery/adoption, WLAN profile and station tracking implementation.
- Runs as a standalone Python daemon supervised by procd.
- Exposes a small local Unix-socket RPC bridge to LuCI through rpcd `file.exec`.
- Provides a LuCI page for AP discovery/adoption, AP reboot/release and a basic dual-band WPA2-PSK profile.
- Does not install Home Assistant or change DHCP, firewall, VLAN or wireless settings automatically.
- AP firmware upgrade and Mesh topology/control are intentionally excluded from this first port.

## Build

After updating and installing feeds:

```sh
make package/tpac/compile V=s
```

The generated APKs are under `bin/packages/<arch>/base/` (or the configured package feed directory).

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

The service defaults to disabled. The controller listens on UDP 5246. The AC certificate and controller state (adopted APs, profiles and station history) are persisted under `/etc/tpac/`. AP discovery still depends on the AP's controller discovery mechanism; configure DHCP Option 138 or the AP's AC address as appropriate for the deployment. This package deliberately does not alter dnsmasq/DHCP settings.

## Important limitations

The first LuCI page is an integration smoke-test interface, not a full replacement for the TP-Link hardware AC. The initial profile form creates a WPA2-PSK SSID on the 2.4 GHz and 5 GHz radios and assigns it to all adopted APs. WPA3, open WLAN, advanced radio optimization, 802.11k/v/r policy, Mesh topology/backhaul management and firmware upgrade are not exposed.

Upstream TPAC is pinned to commit `fb8412af2a0eb1c60a5c99122a6b9045d17a08bb`. The storage adapter replaces the Home Assistant atomic-write helper with a local atomic file write; the rest of the protocol modules are taken from upstream.
