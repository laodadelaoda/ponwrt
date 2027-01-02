"""Replies and configuration sequence for the access point control channel."""
from __future__ import annotations

import hashlib
import logging

from . import capwap
from . import capwap_control as cc
from . import config_file as cf
from . import wifi_profile as wp

LOG = logging.getLogger("tpac.control")

RESPONSES = {
    cc.JOIN_REQUEST: cc.JOIN_RESPONSE_TEMPLATE,
    cc.CONFIG_STATUS_REQUEST: cc.CONFIG_STATUS_RESPONSE_TEMPLATE,
    cc.CHANGE_STATE_EVENT_REQUEST: cc.CHANGE_STATE_EVENT_RESPONSE_TEMPLATE,
    cc.WTP_EVENT_REQUEST: cc.WTP_EVENT_RESPONSE_TEMPLATE,
    cc.ECHO_REQUEST: cc.ECHO_RESPONSE_TEMPLATE,
}


def is_well_formed(message: bytes) -> bool:
    if len(message) < cc.CONTROL_HEADER:
        return False
    if cc.message_type(message) not in cc.MESSAGE_NAMES:
        return False
    declared = int.from_bytes(message[13:15], "big")
    return declared == len(message) - 13


def _vendor_field(message: bytes) -> int | None:
    for etype, value in cc.elements(message):
        if etype == 0x0025 and len(value) >= 8:
            return int.from_bytes(value[4:8], "big")
    return None


def is_config_update_response(message: bytes) -> bool:
    return cc.message_type(message) == cc.CONFIG_UPDATE_RESPONSE


def wlan_request_slot(message: bytes) -> str | None:
    if len(message) < 16 or message[9:11] != cc.VENDOR_MARKER or message[11] != cc.WLAN_CONFIG_REQUEST:
        return None
    for etype, value in cc.elements(message):
        if etype in (1024, 1027) and len(value) >= 2:
            return f"radio{value[0]}_wlan{value[1]}"
    return None


def wlan_response_slot(message: bytes) -> tuple[str, int] | None:
    if len(message) < 16 or message[9:11] != cc.VENDOR_MARKER or message[11] != cc.WLAN_CONFIG_RESPONSE:
        return None
    slot = None
    code = -1
    for etype, value in cc.elements(message):
        if etype == 0x0025 and len(value) >= 8:
            found = wp.SLOT_BY_KEY.get(value[8:10] + value[10:])
            if found is not None:
                slot = found.name
        elif etype == 33 and len(value) >= 4:
            code = int.from_bytes(value[:4], "big")
    return (slot or "", code)


STA_ASSOC_REQ = 2
_RESPONSE_MAC = bytes.fromhex("020000000001")


def assoc_response(txid: int, radio: int, wlan: int, mac: bytes) -> bytes:
    reply = bytearray(cc.ASSOC_RESPONSE_TEMPLATE)
    reply[12] = txid
    at = reply.find(_RESPONSE_MAC)
    reply[at - 2 : at + 6] = bytes((radio, wlan)) + mac
    return bytes(reply)


def response_for(
    message: bytes,
    local_ip: str | bytes = "",
    identity=None,
) -> bytes | None:
    mtype = cc.message_type(message)
    if mtype is None:
        return None
    if mtype == cc.WTP_EVENT_REQUEST:
        for ptype, data in cc.vendor_payloads(message):
            if ptype == STA_ASSOC_REQ and len(data) >= 8:
                return assoc_response(cc.transaction_id(message), data[0], data[1], data[2:8])
    template = RESPONSES.get(mtype)
    if mtype == cc.WTP_EVENT_REQUEST and _vendor_field(message) != cc.WTP_EVENT_FULL_FIELD:
        template = cc.WTP_EVENT_RESPONSE_SHORT
    name = cc.MESSAGE_NAMES.get(mtype, f"type {mtype}")
    if template is None:
        LOG.info("CAPWAP %s: no reply needed", name)
        return None
    if not is_well_formed(template):
        LOG.error(
            "refusing to send a malformed %s: %d bytes, length field %d",
            name, len(template), int.from_bytes(template[13:15], "big"),
        )
        return None
    reply = bytearray(cc.retag(template, cc.transaction_id(message)))
    if local_ip:
        _patch_ipv4(reply, local_ip)
    if identity is not None and template is cc.JOIN_RESPONSE_TEMPLATE:
        reply = bytearray(capwap.retag_identity(bytes(reply), identity))
    (LOG.debug if mtype in (cc.WTP_EVENT_REQUEST, 13) else LOG.info)("CAPWAP %s -> %s (%d bytes)", name,
             cc.MESSAGE_NAMES.get(cc.message_type(reply), "?"), len(reply))
    return bytes(reply)


class ConfigSequence:

    def __init__(
        self,
        local_ip: str | bytes = "",
        country: str | None = None,
        networks: dict[str, wp.WifiNetwork] | None = None,
        ap_mac: bytes | None = None,
        identity=None,
        channels: tuple[int, int] | None = None,
        ap_model: str | None = None,
    ) -> None:
        self._pending = _build_sequence(networks)
        if channels or _radio_caps(ap_model):
            self._pending = [_radio_update(m, channels, ap_model) for m in self._pending]
        if channels or _radio_caps(ap_model) or country or networks:
            self._pending = _patch_ac_cfg_md5(self._pending, country)
        if networks and ap_mac:
            self._pending.append(config_file_message(_FILE_TXID, ap_mac, networks, identity, channels, ap_model))
        self._local_ip = local_ip
        self._country = country
        self._started = False
        self.sent = 0
        self._answered: set[int] = set()

    def advance(self, txid: int) -> bytes | None:
        if txid in self._answered:
            return None
        self._answered.add(txid)
        return self.next()

    @property
    def started(self) -> bool:
        return self._started

    def start(self) -> bytes | None:
        self._started = True
        return self.next()

    def extend(self, messages: list[bytes]) -> None:
        self._pending.extend(messages)
        self._answered.difference_update(m[12] for m in messages)

    def next(self) -> bytes | None:
        if not self._pending:
            return None
        template = bytearray(self._pending.pop(0))
        if self._local_ip:
            _patch_ipv4(template, self._local_ip)
        message = wp.maybe_patch_country(bytes(template), self._country)
        if not is_well_formed(message):
            LOG.error(
                "skipping a malformed configuration update: %d bytes, length field %d",
                len(message), int.from_bytes(message[13:15], "big"),
            )
            return self.next()
        self.sent += 1
        return message


def _radio_caps(
    ap_model: str | None,
) -> tuple[tuple[int, int] | None, int | None, tuple[int, int] | None] | None:
    """Return (capwap_modes, max_sta, max_tx_power_dbm) adapted to the AP model.

    The captured sequence comes from a Wi-Fi 7 ceiling AP (11be modes 0x0c/0x0d,
    max_sta=256, tx_power=24/27 dBm). AP firmware radioEntryVerify rejects the
    entire radio update (including channel and bandwidth) if mode, max_sta, or
    converted power level (>10) exceeds the hardware limits of smaller/Wi-Fi 6 APs.
    """
    if not ap_model:
        return None
    upper = ap_model.upper()
    if upper.startswith("TL-7AP36"):
        return (None, None, (23, 23))
    if upper.startswith("TL-7AP"):
        return None
    if upper.startswith("TL-XAP15"):
        return ((0x06, 0x0B), 64, (22, 22))
    if upper.startswith("TL-XAP"):
        return ((0x0A, 0x0B), 128, None)
    if upper.startswith("TL-AP"):
        return ((0x06, 0x09), 64, (20, 20))
    return None


def _radio_update(
    message: bytes, channels: tuple[int, int] | None, ap_model: str | None = None,
) -> bytes:
    # Keep the initial auto-channel probe. Set the channel in the final radio requests.
    if message[12] not in (0x0D, 0x0E, 0x15, 0x17):
        return message
    caps = _radio_caps(ap_model)
    modes, max_sta, max_pwr = caps if caps is not None else (None, None, None)
    out = bytearray(message)
    offset = cc.CONTROL_HEADER
    for kind, value in cc.elements(message):
        start = offset + 4
        if channels and kind == 1028 and len(value) == 8 and value[0] in (1, 2) and value[2]:
            out[start + 2] = channels[value[0] - 1]
        elif max_pwr is not None and kind == 1041 and len(value) == 4 and value[0] in (1, 2):
            pwr = int.from_bytes(value[2:4], "big")
            cap = max_pwr[value[0] - 1]
            if pwr > cap:
                out[start + 2 : start + 4] = cap.to_bytes(2, "big")
        elif (kind == 37 and len(value) == 36 and value[:10] == bytes.fromhex("0000000000000008001a")
              and value[10] in (1, 2)):
            radio_idx = value[10] - 1
            if modes is not None:
                out[start + 11] = modes[radio_idx]
            if channels and value[12] == 2:
                # The AC radio control uses 0 for 20 MHz, 2 for auto and 3 for 80 MHz.
                out[start + 12] = (0, 3)[radio_idx]
            if max_sta is not None and int.from_bytes(value[14:16], "big") > max_sta:
                out[start + 14 : start + 16] = max_sta.to_bytes(2, "big")
        offset = start + len(value)
    return bytes(out)


_AC_CFG_MD5_PREFIX = bytes.fromhex("00000000000000410010")


def _patch_ac_cfg_md5(messages: list[bytes], country: str | None = None) -> list[bytes]:
    """Derive the 16-byte ac_cfg_md5 (vendor 0x0041, tx=0x2c) from the config sequence.

    AP firmware skips effectCacheCfg when the digest matches its saved ac_cfg_md5,
    so a static digest prevents channel, mode, and bandwidth changes from applying.
    """
    hasher = hashlib.md5()
    if country:
        hasher.update(country.encode())
    for message in messages:
        if message[12] == 0x2C:
            break
        hasher.update(message)
    digest = hasher.digest()
    out: list[bytes] = []
    for message in messages:
        if message[12] == 0x2C:
            patched = bytearray(message)
            offset = cc.CONTROL_HEADER
            for kind, value in cc.elements(message):
                start = offset + 4
                if kind == 37 and len(value) == 26 and value[:10] == _AC_CFG_MD5_PREFIX:
                    patched[start + 10 : start + 26] = digest
                offset = start + len(value)
            out.append(bytes(patched))
        else:
            out.append(message)
    return out


def ac_cfg_md5_message(txid: int, payload: bytes) -> bytes:
    """Build a vendor 0x0041 (ac_cfg_md5) Config Update Request to trigger effectCacheCfg."""
    digest = hashlib.md5(payload).digest()
    value = _AC_CFG_MD5_PREFIX + digest
    return cc.build(cc.CONFIG_UPDATE_REQUEST, txid, b"\x00\x25" + len(value).to_bytes(2, "big") + value)


def config_file_message(
    txid: int, ap_mac: bytes, networks: dict[str, wp.WifiNetwork], identity=None,
    channels: tuple[int, int] | None = None,
    ap_model: str | None = None,
) -> bytes:
    model = identity.config_model if identity is not None else None
    return cf.message(txid, ap_mac, cf.wireless_file(networks, model, channels, ap_model))


_SYNC_NAME = b"admin/system/nonmesh_config"


def sync_notify_messages(txids: tuple[int, int], version: int) -> list[bytes]:
    messages = []
    for txid in txids:
        message = bytearray(cc.CONFIG_SYNC_TEMPLATE)
        message[12] = txid
        at = message.find(_SYNC_NAME) - 24
        message[at : at + 4] = (version & 0xFFFFFFFF).to_bytes(4, "big")
        messages.append(bytes(message))
    return messages


FACTORY_RESET_VERSION = 0x10


def factory_reset_config(txid: int) -> bytes:
    return sync_notify_messages((txid,), FACTORY_RESET_VERSION)[0]


_FILE_TXID = 0xF0


def live_changes(
    old: dict[str, wp.WifiNetwork],
    new: dict[str, wp.WifiNetwork],
    txids,
) -> list[tuple[str, str, list[bytes]]]:
    changes: list[tuple[str, str, list[bytes]]] = []
    for slot in old:
        if slot not in new:
            changes.append(("delete", slot, [wp.encode_delete(wp.SLOT_BY_NAME[slot], next(txids))]))
    for slot, network in new.items():
        if slot not in old:
            info = wp.SLOT_BY_NAME[slot]
            messages = [wp.encode(info, next(txids), network)]
            first = next(txids)
            messages += _wlan_update_pair(info, first, second=next(txids))
            changes.append(("add", slot, messages))
        elif old[slot] != network:
            info = wp.SLOT_BY_NAME[slot]
            messages = [wp.encode_delete(info, next(txids)), wp.encode(info, next(txids), network)]
            first = next(txids)
            messages += _wlan_update_pair(info, first, second=next(txids))
            changes.append(("update", slot, messages))
    return changes


def _wlan_update_pair(slot: wp.Slot, txid: int, second: int | None = None) -> list[bytes]:
    enable, detail = (bytearray(cc.CONFIG_UPDATE_SEQUENCE[i]) for i in (_PAIR_AT, _PAIR_AT + 1))
    enable[12] = txid
    enable[-2], enable[-1] = slot.radio_id, slot.wlan_id
    detail[12] = txid + 1 if second is None else second
    detail[-13], detail[-8] = slot.radio_id, slot.wlan_id
    return [bytes(enable), bytes(detail)]


_PAIR_AT = next(i for i, m in enumerate(cc.CONFIG_UPDATE_SEQUENCE) if m[12] == 0x1C)
_EXTRA_TXID = 0x80


def _build_sequence(networks: dict[str, wp.WifiNetwork] | None) -> list[bytes]:
    sequence: list[bytes] = []
    templated = {slot for slot, _ in cc.WLAN_PUSH_BEFORE.values()}
    for message in cc.CONFIG_UPDATE_SEQUENCE:
        push = cc.WLAN_PUSH_BEFORE.get(message[12])
        if push and networks and push[0] in networks:
            sequence.append(wp.encode(wp.SLOT_BY_NAME[push[0]], push[1], networks[push[0]]))
        if networks and message[12] == 0x27:
            txid = _EXTRA_TXID
            for name, network in networks.items():
                if name not in templated:
                    slot = wp.SLOT_BY_NAME[name]
                    sequence.append(wp.encode(slot, txid, network))
                    sequence.extend(_wlan_update_pair(slot, txid + 1))
                    txid += 3
        sequence.append(message)
    return sequence


def _patch_ipv4(message: bytearray, local_ip: str | bytes) -> None:
    if isinstance(local_ip, (bytes, bytearray)):
        packed = bytes(local_ip)[:4]
    else:
        packed = bytes(int(part) for part in local_ip.split("."))
    off = cc.CONTROL_HEADER
    while off + 4 <= len(message):
        etype = int.from_bytes(message[off : off + 2], "big")
        elen = int.from_bytes(message[off + 2 : off + 4], "big")
        if off + 4 + elen > len(message):
            return
        if etype == 0x000A and elen >= 4:
            message[off + 4 : off + 8] = packed
        off += 4 + elen
