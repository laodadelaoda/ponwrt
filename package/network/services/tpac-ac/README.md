# TPAC AC for PonWrt

This package ports the CAPWAP control plane from TPAC to OpenWrt without the
Home Assistant runtime. It is intentionally a separate service and does not
modify the wireless driver, hostapd, MAPD, WAPP, or the forwarding datapath.

## Source and provenance

The protocol implementation is derived from the canonical upstream
`janlay/tpac` (the `laodadelaoda/tpac` fork was at the same commit) at `fb8412af2a0eb1c60a5c99122a6b9045d17a08bb` (GPL-3.0).
Only the protocol/runtime modules are included; Home Assistant entities,
config flow, panel, and coordinator are not installed. The HA-specific atomic
storage helper is replaced with an equivalent standard-library implementation.

## Install and enable

Install `tpac-ac` and `luci-app-tpac-ac`, then configure the AP-facing L3 interface. If installed on a running system, reload rpcd once so it discovers the new ubus plugin:

```sh
/etc/init.d/rpcd reload
uci set tpac-ac.main.enabled='1'
uci set tpac-ac.main.interface='br-lan'
uci commit tpac-ac
/etc/init.d/tpac-ac enable
/etc/init.d/tpac-ac restart
```

The service is disabled by default. It binds UDP 5246 only when enabled.
Ensure no other controller owns UDP 5246 and that the AP can reach this device.
The controller only sends Discovery Response to APs explicitly adopted through
the `tpac` ubus object.

## Initial ubus API

- `ubus call tpac status '{}'`
- `ubus call tpac events '{"since":0}'`
- `ubus call tpac adopt '{"identity":"<AP MAC or serial>"}'`
- `ubus call tpac forget '{"identity":"<AP MAC or serial>"}'`
- `ubus call tpac profiles '{}'`

Additional methods expose profile assignment/import, country/channel settings,
LED, reboot, factory reset, and upgrade status. The LuCI page is available under **Network → TP-Link AC** for discovery,
status, adoption, and forgetting APs. Profile editing and the remaining control
actions are currently exposed through ubus; the LuCI profile editor is a later
increment. Profiles contain Wi-Fi PSKs, so keep the `tpac` ubus ACL restricted
to trusted administrator sessions.

## Current limitations

This is the first OpenWrt service port, not a claim of full vendor AC parity.
The current CAPWAP implementation is IPv4-oriented, uses the TPAC DTLS
implementation and its existing model capability rules, and does not implement
the CAPWAP data-tunnel forwarding plane or a complete EasyMesh controller.
WPA3-SAE/open networks remain unsupported by the upstream profile code.
