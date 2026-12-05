#!/usr/bin/python3
"""Root-owned NetworkManager broker for narrowly-scoped WallVision changes.

The HTTP daemon connects through a systemd socket. Every request is bounded,
strictly typed, and authorized with SO_PEERCRED; no shell or secret argv.
"""
import fcntl
import hashlib
import hmac
import ipaddress
import json
import os
import pwd
import re
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

NMCLI = "/usr/bin/nmcli"
SYSTEMD_RUN = "/usr/bin/systemd-run"
SYSTEMCTL = "/usr/bin/systemctl"
HELPER = "/usr/lib/wallvision/network-helper.py"
STATE_DIR = Path("/var/lib/wallvision/network")
RUNTIME_DIR = Path("/run/wallvision-network")
MAX_REQUEST = 65536
MAX_OUTPUT = 65536
ROLLBACK_SECONDS = 90
INTERFACE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,15}$")
MAC_RE = re.compile(r"^(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$")
TXN_RE = re.compile(r"^[0-9a-f]{32}$")
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "LC_ALL": "C"}


class BrokerError(Exception):
    pass


def run_exec(command, timeout=15, check=True):
    """Run a fixed executable with argv only and bounded output."""
    try:
        result = subprocess.run(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=timeout, env=ENV, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise BrokerError("network operation timed out") from error
    except OSError as error:
        raise BrokerError("required system command is unavailable") from error
    if len(result.stdout) > MAX_OUTPUT or len(result.stderr) > MAX_OUTPUT:
        raise BrokerError("system command output exceeded its limit")
    if check and result.returncode != 0:
        raise BrokerError("NetworkManager rejected the requested operation")
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError as error:
        raise BrokerError("system command returned invalid text") from error


def split_nmcli(line, delimiter=":"):
    fields, current, escaped = [], [], False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == delimiter:
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\")
    fields.append("".join(current))
    return fields


def peer_uid(connection):
    if not hasattr(socket, "SO_PEERCRED"):
        raise BrokerError("peer credential verification is unavailable")
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    _pid, uid, _gid = struct.unpack("3i", credentials)
    try:
        expected_uid = pwd.getpwnam("wallvision").pw_uid
    except KeyError as error:
        raise BrokerError("WallVision system account is not installed") from error
    if uid != expected_uid:
        raise BrokerError("unauthorized local network broker client")
    return uid


def read_request(connection):
    connection.settimeout(5)
    chunks = bytearray()
    while True:
        chunk = connection.recv(min(8192, MAX_REQUEST + 1 - len(chunks)))
        if not chunk:
            break
        chunks.extend(chunk)
        if len(chunks) > MAX_REQUEST:
            raise BrokerError("request exceeds size limit")
    if not chunks:
        raise BrokerError("empty request")
    try:
        def unique_pairs(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("duplicate JSON field")
                result[key] = item
            return result
        decoder = json.JSONDecoder(object_pairs_hook=unique_pairs, parse_constant=lambda _v: (_ for _ in ()).throw(ValueError("invalid JSON constant")))
        text = chunks.decode("utf-8")
        value, end = decoder.raw_decode(text)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise BrokerError("request is not valid UTF-8 JSON") from error
    if text[end:].strip():
        raise BrokerError("request contains trailing data")
    if not isinstance(value, dict):
        raise BrokerError("request must be a JSON object")
    return value


def validate_keys(value, required, optional=()):
    if not isinstance(value, dict):
        raise BrokerError("invalid request object")
    keys = set(value)
    if not set(required).issubset(keys) or keys - set(required) - set(optional):
        raise BrokerError("request contains missing or unknown fields")


def validate_interface(value):
    if not isinstance(value, str) or not INTERFACE_RE.fullmatch(value):
        raise BrokerError("invalid network interface name")
    return value


def keyfile_escape(value):
    if not isinstance(value, str) or "\x00" in value:
        raise BrokerError("invalid NetworkManager keyfile value")
    value = value.replace("\\", "\\\\").replace(";", "\\;")
    value = value.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    if value.startswith(" "):
        value = "\\s" + value[1:]
    if value.endswith(" "):
        value = value[:-1] + "\\s"
    return value


def validate_ip_settings(settings, family):
    if settings is None:
        settings = {"method": "auto"}
    validate_keys(settings, ("method",), ("addresses", "gateway", "dns", "route_metric", "routes"))
    method = settings["method"]
    allowed_methods = ("auto", "manual", "disabled") if family == 4 else ("auto", "manual", "ignore")
    if method not in allowed_methods:
        raise BrokerError("invalid IP configuration method")
    addresses = settings.get("addresses", [])
    dns = settings.get("dns", [])
    gateway = settings.get("gateway")
    metric = settings.get("route_metric", 100)
    if not isinstance(addresses, list) or len(addresses) > 8:
        raise BrokerError("invalid IP address list")
    if not isinstance(dns, list) or len(dns) > 4:
        raise BrokerError("invalid DNS server list")
    if not isinstance(metric, int) or isinstance(metric, bool) or not 0 <= metric <= 65535:
        raise BrokerError("invalid route metric")
    parsed_addresses = []
    for address in addresses:
        try:
            parsed = ipaddress.ip_interface(address)
        except (ValueError, TypeError) as error:
            raise BrokerError("invalid interface address") from error
        if parsed.version != family:
            raise BrokerError("address family does not match IP settings")
        parsed_addresses.append(str(parsed))
    parsed_dns = []
    for server in dns:
        try:
            parsed = ipaddress.ip_address(server)
        except (ValueError, TypeError) as error:
            raise BrokerError("invalid DNS address") from error
        if parsed.version != family:
            raise BrokerError("DNS address family does not match IP settings")
        parsed_dns.append(str(parsed))
    if gateway is not None:
        try:
            parsed_gateway = ipaddress.ip_address(gateway)
        except (ValueError, TypeError) as error:
            raise BrokerError("invalid gateway address") from error
        if parsed_gateway.version != family:
            raise BrokerError("gateway family does not match IP settings")
        gateway = str(parsed_gateway)
    routes = settings.get("routes", [])
    if not isinstance(routes, list) or len(routes) > 32:
        raise BrokerError("invalid static route list")
    parsed_routes = []
    for route in routes:
        validate_keys(route, ("destination", "next_hop"), ("metric",))
        try:
            destination = ipaddress.ip_network(route["destination"], strict=False)
            next_hop = ipaddress.ip_address(route["next_hop"])
        except (ValueError, TypeError) as error:
            raise BrokerError("invalid static route") from error
        if destination.version != family or next_hop.version != family:
            raise BrokerError("static route address family does not match IP settings")
        route_metric = route.get("metric", 100)
        if not isinstance(route_metric, int) or isinstance(route_metric, bool) or not 0 <= route_metric <= 65535:
            raise BrokerError("invalid static route metric")
        parsed_routes.append({
            "destination": str(destination), "next_hop": str(next_hop), "metric": route_metric,
        })
    if method == "manual" and not parsed_addresses:
        raise BrokerError("manual IP mode requires at least one address")
    if method in ("disabled", "ignore") and parsed_routes:
        raise BrokerError("static routes require an enabled IP family")
    if method != "manual" and (parsed_addresses or gateway or parsed_dns):
        raise BrokerError("addresses, gateway and DNS require manual IP mode")
    return {
        "method": method, "addresses": parsed_addresses, "gateway": gateway,
        "dns": parsed_dns, "route_metric": metric, "routes": parsed_routes,
    }


def validate_profile_request(request):
    validate_keys(
        request, ("op", "interface", "expected_mac", "kind", "ipv4"),
        ("ssid", "security", "password", "ipv6", "autoconnect_priority"),
    )
    if request["op"] != "apply_profile":
        raise BrokerError("unsupported operation")
    interface = validate_interface(request["interface"])
    expected_mac = request["expected_mac"]
    if not isinstance(expected_mac, str) or (expected_mac and not MAC_RE.fullmatch(expected_mac)):
        raise BrokerError("invalid expected MAC address")
    kind = request["kind"]
    if kind not in ("ethernet", "wifi"):
        raise BrokerError("unsupported adapter type")
    ipv4 = validate_ip_settings(request["ipv4"], 4)
    ipv6 = validate_ip_settings(request.get("ipv6", {"method": "auto"}), 6)
    priority = request.get("autoconnect_priority", 0)
    if not isinstance(priority, int) or isinstance(priority, bool) or not -999 <= priority <= 999:
        raise BrokerError("invalid autoconnect priority")
    ssid = request.get("ssid")
    security = request.get("security", "open")
    password = request.get("password")
    if kind == "wifi":
        if not isinstance(ssid, str) or not ssid or len(ssid.encode("utf-8")) > 32 or any(ord(c) < 32 for c in ssid):
            raise BrokerError("invalid Wi-Fi SSID")
        if security not in ("open", "wpa-psk"):
            raise BrokerError("unsupported Wi-Fi security mode")
        if security == "open" and password not in (None, ""):
            raise BrokerError("open Wi-Fi must not include a password")
        if security == "wpa-psk":
            if not isinstance(password, str):
                raise BrokerError("Wi-Fi password is required")
            valid_passphrase = 8 <= len(password.encode("utf-8")) <= 63 and all(32 <= ord(c) <= 126 for c in password)
            valid_hex = len(password) == 64 and all(c in "0123456789abcdefABCDEF" for c in password)
            if not (valid_passphrase or valid_hex):
                raise BrokerError("Wi-Fi password must be a WPA2 passphrase or 64-digit PSK")
    elif any(key in request for key in ("ssid", "security", "password")):
        raise BrokerError("Wi-Fi fields are not valid for Ethernet")
    return {
        "interface": interface, "expected_mac": expected_mac.lower() if expected_mac else "",
        "kind": kind, "ssid": ssid, "security": security, "password": password,
        "ipv4": ipv4, "ipv6": ipv6, "autoconnect_priority": priority,
    }


def device_snapshot(interface):
    inventory = run_exec([
        NMCLI, "--terse", "--escape", "yes", "--fields", "DEVICE,TYPE",
        "device", "status",
    ])
    device_type = None
    for line in inventory.splitlines():
        fields = split_nmcli(line)
        if len(fields) >= 2 and fields[0] == interface:
            device_type = fields[1]
            break
    if device_type is None:
        raise BrokerError("selected network adapter is not present")
    details = run_exec([
        NMCLI, "--get-values", "GENERAL.TYPE,GENERAL.HWADDR,GENERAL.CON-UUID",
        "device", "show", interface,
    ]).splitlines()
    details += [""] * (3 - len(details))
    return {
        "kind": details[0].strip() or device_type,
        "mac": details[1].strip().lower() if details[1].strip() not in ("", "--") else "",
        "connection_uuid": details[2].strip() if details[2].strip() not in ("", "--") else "",
    }


def ip_keyfile_section(name, settings):
    lines = ["[" + name + "]", "method=" + settings["method"], "route-metric=" + str(settings["route_metric"])]
    if settings["method"] == "manual":
        for index, address in enumerate(settings["addresses"], 1):
            lines.append("address" + str(index) + "=" + address)
        if settings["gateway"]:
            lines.append("gateway=" + settings["gateway"])
        if settings["dns"]:
            lines.append("dns=" + ";".join(settings["dns"]) + ";")
    for index, route in enumerate(settings["routes"], 1):
        lines.append(
            "route" + str(index) + "=" + route["destination"] + "," +
            route["next_hop"] + "," + str(route["metric"])
        )
    return lines


def build_keyfile(profile):
    lines = [
        "[connection]",
        "id=WallVision-" + profile["interface"] + "-" + profile["candidate_uuid"],
        "uuid=" + profile["candidate_uuid"],
        "type=" + profile["kind"],
        "interface-name=" + profile["interface"],
        "autoconnect=false",
        "autoconnect-priority=" + str(profile["autoconnect_priority"]),
    ]
    if profile["kind"] == "ethernet":
        lines.append("[ethernet]")
    else:
        lines.extend(["[wifi]", "mode=infrastructure", "ssid=" + keyfile_escape(profile["ssid"])])
        if profile["security"] == "wpa-psk":
            lines.extend(["[wifi-security]", "key-mgmt=wpa-psk", "psk=" + keyfile_escape(profile["password"])])
    lines.extend(ip_keyfile_section("ipv4", profile["ipv4"]))
    lines.extend(ip_keyfile_section("ipv6", profile["ipv6"]))
    return "\n".join(lines) + "\n"


def atomic_json(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".txn-", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, separators=(",", ":"), ensure_ascii=True)
            stream.write("\n")
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def transaction_path(transaction_id):
    if not isinstance(transaction_id, str) or not TXN_RE.fullmatch(transaction_id):
        raise BrokerError("invalid network transaction identifier")
    return STATE_DIR / (transaction_id + ".json")


def timer_unit(transaction_id):
    return "wallvision-network-rollback-" + transaction_id


def start_rollback_timer(transaction_id):
    run_exec([
        SYSTEMD_RUN, "--quiet", "--collect", "--unit=" + timer_unit(transaction_id),
        "--on-active=" + str(ROLLBACK_SECONDS) + "s",
        "/usr/bin/python3", HELPER, "--rollback", transaction_id,
    ], timeout=15)


def stop_rollback_timer(transaction_id):
    run_exec([SYSTEMCTL, "stop", timer_unit(transaction_id) + ".timer"], timeout=10, check=False)


def apply_profile(request):
    profile = validate_profile_request(request)
    device = device_snapshot(profile["interface"])
    if device["kind"] != profile["kind"]:
        raise BrokerError("selected adapter type changed")
    if profile["expected_mac"] and device["mac"] != profile["expected_mac"]:
        raise BrokerError("selected adapter MAC address changed")

    transaction_id = uuid.uuid4().hex
    candidate_uuid = str(uuid.uuid4())
    token = secrets.token_urlsafe(32)
    profile["candidate_uuid"] = candidate_uuid
    old_uuid = device["connection_uuid"]
    state = {
        "id": transaction_id, "status": "preparing", "interface": profile["interface"],
        "old_uuid": old_uuid, "candidate_uuid": candidate_uuid,
        "autoconnect_priority": profile["autoconnect_priority"],
        "token_sha256": hashlib.sha256(token.encode("ascii")).hexdigest(),
    }
    state_file = transaction_path(transaction_id)
    atomic_json(state_file, state)
    RUNTIME_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    keyfile = RUNTIME_DIR / (candidate_uuid + ".nmconnection")
    try:
        fd = os.open(keyfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(build_keyfile(profile))
        run_exec([NMCLI, "connection", "load", str(keyfile)], timeout=15)
        start_rollback_timer(transaction_id)
        run_exec([
            NMCLI, "connection", "up", "uuid", candidate_uuid,
            "ifname", profile["interface"],
        ], timeout=35)
        state["status"] = "pending"
        atomic_json(state_file, state)
    except Exception as error:
        stop_rollback_timer(transaction_id)
        run_exec([NMCLI, "connection", "delete", "uuid", candidate_uuid], timeout=10, check=False)
        if old_uuid:
            run_exec([NMCLI, "connection", "up", "uuid", old_uuid, "ifname", profile["interface"]], timeout=25, check=False)
        try:
            state_file.unlink()
        except FileNotFoundError:
            pass
        if isinstance(error, BrokerError):
            raise
        raise BrokerError("network profile could not be activated; previous connection restored") from error
    finally:
        try:
            keyfile.unlink()
        except FileNotFoundError:
            pass
    return {
        "transaction_id": transaction_id, "token": token,
        "rollback_seconds": ROLLBACK_SECONDS, "interface": profile["interface"],
    }


def load_transaction(transaction_id):
    path = transaction_path(transaction_id)
    try:
        with path.open("r", encoding="utf-8") as stream:
            state = json.load(stream)
    except (OSError, ValueError) as error:
        raise BrokerError("network transaction is unavailable") from error
    required = ("id", "status", "interface", "candidate_uuid", "old_uuid",
                "autoconnect_priority", "token_sha256")
    if not isinstance(state, dict) or state.get("id") != transaction_id or any(key not in state for key in required):
        raise BrokerError("network transaction state is invalid")
    if not INTERFACE_RE.fullmatch(str(state["interface"])):
        raise BrokerError("network transaction interface is invalid")
    return path, state


def transaction_lock(transaction_id):
    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_path = STATE_DIR / (transaction_id + ".lock")
    stream = lock_path.open("a")
    fcntl.flock(stream, fcntl.LOCK_EX)
    return stream


def confirm_transaction(request):
    validate_keys(request, ("op", "transaction_id", "token"))
    transaction_id = request["transaction_id"]
    path = transaction_path(transaction_id)
    lock = transaction_lock(transaction_id)
    try:
        path, state = load_transaction(transaction_id)
        token = request["token"]
        if not isinstance(token, str) or len(token) > 256:
            raise BrokerError("invalid confirmation token")
        supplied = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(supplied, state.get("token_sha256", "")):
            raise BrokerError("network transaction confirmation failed")
        if state.get("status") != "pending":
            raise BrokerError("network transaction is not awaiting confirmation")
        run_exec([
            NMCLI, "connection", "modify", "uuid", state["candidate_uuid"],
            "connection.autoconnect", "yes",
            "connection.autoconnect-priority", str(state["autoconnect_priority"]),
        ], timeout=15)
        stop_rollback_timer(transaction_id)
        path.unlink()
        return {"confirmed": True, "interface": state["interface"]}
    finally:
        lock.close()


def rollback_transaction(transaction_id):
    path = transaction_path(transaction_id)
    lock = transaction_lock(transaction_id)
    try:
        try:
            path, state = load_transaction(transaction_id)
        except BrokerError:
            return {"rolled_back": False, "reason": "transaction no longer exists"}
        if state.get("status") not in ("preparing", "pending"):
            raise BrokerError("network transaction state cannot be rolled back")
        interface = state["interface"]
        candidate_uuid = state["candidate_uuid"]
        old_uuid = state.get("old_uuid")
        run_exec([NMCLI, "connection", "down", "uuid", candidate_uuid], timeout=15, check=False)
        if old_uuid:
            run_exec([NMCLI, "connection", "up", "uuid", old_uuid, "ifname", interface], timeout=30)
        run_exec([NMCLI, "connection", "delete", "uuid", candidate_uuid], timeout=15, check=False)
        stop_rollback_timer(transaction_id)
        path.unlink()
        return {"rolled_back": True, "interface": interface}
    finally:
        lock.close()



def list_profiles():
    output = run_exec([
        NMCLI, "--terse", "--escape", "yes", "--fields",
        "UUID,NAME,TYPE,DEVICE,AUTOCONNECT,AUTOCONNECT-PRIORITY",
        "connection", "show",
    ], timeout=10)
    profiles = []
    for line in output.splitlines():
        fields = split_nmcli(line)
        if len(fields) < 6:
            continue
        profile_uuid, name, kind, device, autoconnect, priority = fields[:6]
        if not name.startswith("WallVision-") or not UUID_RE.fullmatch(profile_uuid):
            continue
        interface = run_exec([
            NMCLI, "--get-values", "connection.interface-name",
            "connection", "show", "uuid", profile_uuid,
        ], timeout=5, check=False).strip()
        ssid = None
        if kind == "wifi":
            ssid = run_exec([
                NMCLI, "--get-values", "802-11-wireless.ssid",
                "connection", "show", "uuid", profile_uuid,
            ], timeout=5, check=False).strip() or None
        try:
            route_priority = int(priority)
        except ValueError:
            route_priority = 0
        profiles.append({
            "uuid": profile_uuid, "name": ssid or name, "kind": kind,
            "interface": interface or None, "active": device not in ("", "--"),
            "autoconnect": autoconnect.lower() == "yes",
            "priority": route_priority,
        })
    profiles.sort(key=lambda item: (item["interface"] or "", -item["priority"], item["name"]))
    return {"profiles": profiles}


def owned_profile(profile_uuid):
    if not isinstance(profile_uuid, str) or not UUID_RE.fullmatch(profile_uuid):
        raise BrokerError("invalid connection profile identifier")
    for profile in list_profiles()["profiles"]:
        if profile["uuid"].lower() == profile_uuid.lower():
            return profile
    raise BrokerError("connection profile is not managed by WallVision")


def set_profile_priority(request):
    validate_keys(request, ("op", "uuid", "priority"))
    profile = owned_profile(request["uuid"])
    priority = request["priority"]
    if not isinstance(priority, int) or isinstance(priority, bool) or not -999 <= priority <= 999:
        raise BrokerError("invalid autoconnect priority")
    run_exec([
        NMCLI, "connection", "modify", "uuid", profile["uuid"],
        "connection.autoconnect", "yes",
        "connection.autoconnect-priority", str(priority),
    ], timeout=10)
    return {"updated": True, "uuid": profile["uuid"], "priority": priority}


def delete_profile(request):
    validate_keys(request, ("op", "uuid"))
    profile = owned_profile(request["uuid"])
    if profile["active"]:
        raise BrokerError("active connection profile cannot be deleted")
    run_exec([NMCLI, "connection", "delete", "uuid", profile["uuid"]], timeout=10)
    return {"deleted": True, "uuid": profile["uuid"]}


def dispatch(request):
    operation = request.get("op")
    if operation == "apply_profile":
        return apply_profile(request)
    if operation == "confirm":
        return confirm_transaction(request)
    if operation == "list_profiles":
        validate_keys(request, ("op",))
        return list_profiles()
    if operation == "set_profile_priority":
        return set_profile_priority(request)
    if operation == "delete_profile":
        return delete_profile(request)
    if operation == "rollback":
        validate_keys(request, ("op", "transaction_id", "token"))
        _path, state = load_transaction(request["transaction_id"])
        supplied = request["token"]
        if not isinstance(supplied, str) or not hmac.compare_digest(
            hashlib.sha256(supplied.encode("utf-8")).hexdigest(), state.get("token_sha256", "")
        ):
            raise BrokerError("network transaction confirmation failed")
        return rollback_transaction(request["transaction_id"])
    raise BrokerError("unsupported network broker operation")


def serve_connection(connection):
    peer_uid(connection)
    request = read_request(connection)
    result = dispatch(request)
    payload = json.dumps({"ok": True, **result}, separators=(",", ":")).encode("utf-8") + b"\n"
    if len(payload) > MAX_OUTPUT:
        raise BrokerError("response exceeds size limit")
    connection.sendall(payload)


def main():
    if os.geteuid() != 0:
        raise SystemExit("network broker must run as root")
    if sys.argv[1:] and len(sys.argv) == 3 and sys.argv[1] == "--rollback":
        rollback_transaction(sys.argv[2])
        return 0
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM, fileno=os.dup(3))
    connection, _address = server.accept()
    with connection:
        try:
            serve_connection(connection)
        except BrokerError as error:
            payload = json.dumps({"ok": False, "error": str(error)}).encode("utf-8") + b"\n"
            connection.sendall(payload[:MAX_OUTPUT])
            return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokerError as error:
        print("wallvision-network: " + str(error), file=sys.stderr)
        raise SystemExit(2)
