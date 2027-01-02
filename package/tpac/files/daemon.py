"""OpenWrt service wrapper around the upstream TPAC CAPWAP controller."""
from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import socketserver
import threading
from pathlib import Path

from .certificate import ensure_certificate
from .controller import Controller
from . import wifi_profile as wp

LOG = logging.getLogger("tpac.openwrt")
STATE_DIR = Path("/etc/tpac/state")
SOCKET_PATH = Path("/var/run/tpac.sock")

class RpcHandler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            line = self.rfile.readline(1024 * 1024)
            if not line:
                return
            request = json.loads(line.decode("utf-8"))
            result = self.server.dispatch(request)
            response = {"ok": True, "result": result}
        except Exception as error:
            LOG.exception("RPC request failed")
            response = {"ok": False, "error": str(error)}
        self.wfile.write((json.dumps(response, ensure_ascii=False, default=str) + "\n").encode())

class RpcServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, path, controller):
        self.controller = controller
        super().__init__(str(path), RpcHandler)
        self.timeout = 1.0

    def dispatch(self, request):
        if not isinstance(request, dict):
            raise ValueError("request must be an object")
        action = request.get("action")
        c = self.controller
        if action == "status":
            return {
                "devices": c.devices(),
                "profiles": c.profiles.list(),
                "sessions": c.sessions(),
                "stats": dict(c.counters),
                "last_request_at": c.last_request_at,
            }
        if action == "events":
            return c.events(int(request.get("since", 0)))
        identity = str(request.get("identity", "")).lower()
        if action == "adopt":
            ok = c.adopt(identity)
        elif action == "forget":
            ok = c.forget(identity)
        elif action == "reboot":
            ok = c.reboot(identity)
        elif action == "factory_reset":
            ok = c.factory_reset(identity)
        elif action == "set_led":
            ok = c.set_led(identity, bool(request.get("on")))
        elif action == "set_country":
            ok = c.set_country(identity, str(request.get("country", "")))
        elif action == "set_channels":
            ok = c.set_channels(identity, request.get("channel_2g"), request.get("channel_5g"))
        elif action == "assign_profiles":
            names = request.get("names", [])
            if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                raise ValueError("names must be a list of profile names")
            ok = c.assign_profiles(identity, names)
        elif action == "save_profile":
            name = str(request.get("name", "")).strip()
            raw = request.get("networks")
            if not isinstance(raw, dict) or not raw:
                raise ValueError("networks must be a non-empty object")
            networks = {slot: wp.network_from_json(fields) for slot, fields in raw.items()}
            for slot, network in networks.items():
                ssid_bytes = network.ssid.encode("utf-8")
                password_bytes = network.password.encode("utf-8")
                if not 1 <= len(ssid_bytes) <= 32:
                    raise ValueError(f"{slot}: SSID must be 1-32 UTF-8 bytes")
                if not 8 <= len(password_bytes) <= 63:
                    raise ValueError(f"{slot}: WPA2 password must be 8-63 UTF-8 bytes")
                if type(network.vlan) is not int or not 0 <= network.vlan <= 4094:
                    raise ValueError(f"{slot}: VLAN must be an integer from 0 to 4094")
            c.check_new_profile(name, networks)
            c.profiles.save(name, networks)
            ok = True
        elif action == "delete_profile":
            ok = c.delete_profile(str(request.get("name", "")))
        elif action == "push_profile":
            return c.push_profile(str(request.get("name", "")))
        else:
            raise ValueError("unsupported action")
        if not ok:
            raise ValueError("action rejected: AP may be unknown, not adopted, or disconnected")
        return {"accepted": True}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interface", default="br-lan")
    parser.add_argument("--port", type=int, default=5246)
    parser.add_argument("--ac-name", default="TL-R470GP-AC")
    parser.add_argument("--ac-firmware", default="1.3.0 Build 260520 Rel.57841")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    certificate, key = ensure_certificate(Path("/etc"))
    controller = Controller(
        ac_name=args.ac_name, ac_firmware=args.ac_firmware,
        certificate=certificate, key=key, interface=args.interface,
        port=args.port, state_dir=STATE_DIR,
    )
    capwap_thread = threading.Thread(target=controller.serve_forever, name="tpac-capwap", daemon=True)
    capwap_thread.start()

    try:
        SOCKET_PATH.unlink(missing_ok=True)
        server = RpcServer(SOCKET_PATH, controller)
        os.chmod(SOCKET_PATH, 0o660)
    except Exception:
        controller.stop()
        raise

    stopping = threading.Event()
    def stop(_signum, _frame):
        stopping.set()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    LOG.info("TPAC started: interface=%s UDP=%d", args.interface, args.port)
    try:
        while not stopping.is_set():
            server.handle_request()
    finally:
        server.server_close()
        controller.stop()
        capwap_thread.join(timeout=3)
        SOCKET_PATH.unlink(missing_ok=True)

if __name__ == "__main__":
    main()
