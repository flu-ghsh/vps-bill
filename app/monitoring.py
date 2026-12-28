from __future__ import annotations

import asyncio
import re
import ipaddress
import socket


def valid_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(str(value or "").strip())
        return True
    except ValueError:
        return False


def normalize_target(value: str) -> str:
    value = str(value or "").strip()
    if valid_ip(value):
        return str(ipaddress.ip_address(value))
    try:
        name = value.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValueError("Некорректное DNS-имя") from None
    labels = name.rstrip(".").split(".")
    if (len(name.rstrip(".")) > 253 or not labels or
            not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", x) for x in labels)
            or all(x.isdigit() for x in labels) or name.endswith("..")):
        raise ValueError("Введите DNS-имя или IPv4/IPv6 без протокола и порта")
    return name


async def resolve_target(target: str, timeout: int) -> str:
    target = normalize_target(target)
    if valid_ip(target):
        return target
    records = await asyncio.wait_for(
        asyncio.get_running_loop().getaddrinfo(target, None, type=socket.SOCK_STREAM),
        timeout=timeout,
    )
    # Prefer IPv4 where available; IPv6-only names are supported too.
    addresses = [r[4][0] for r in records if r[0] in (socket.AF_INET, socket.AF_INET6)]
    if not addresses:
        raise OSError("DNS: no addresses")
    selected = min(set(addresses), key=lambda ip: (ipaddress.ip_address(ip).version, int(ipaddress.ip_address(ip)), ip))
    if len(set(addresses)) > 1:
        print(f"[DNS] {target}: {', '.join(sorted(set(addresses)))}; selected {selected}", flush=True)
    return selected


async def card_address_suffix(target: str, timeout: int = 3) -> str:
    """Resolve on card rendering; never replace the stored DNS name."""
    if not target or valid_ip(target):
        return ""
    try:
        return await resolve_target(target, timeout)
    except (OSError, ValueError, TimeoutError):
        return "ошибка DNS"


async def ping_once(ip: str, timeout: int) -> bool:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping", "-n", "-c", "1", "-W", str(timeout), ip,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        return await asyncio.wait_for(proc.wait(), timeout=timeout + 2) == 0
    except Exception as exc:
        print(f"ping {ip} failed: {exc}", flush=True)
        return False


async def ping_probe(ip: str, timeout: int, *, attempts: int = 3, delay: float = 2.0) -> bool:
    if not valid_ip(ip):
        return False
    for attempt in range(max(1, attempts)):
        if await ping_once(ip, timeout):
            return True
        if attempt + 1 < attempts:
            await asyncio.sleep(delay)
    return False


async def tcp_probe_detailed(ip: str, port: int, timeout: int) -> tuple[bool, str]:
    """Return (host_reachable, tcp_status).

    tcp_status values:
      ok       - TCP connection established;
      refused  - target returned TCP RST (host reachable, service/port closed);
      timeout  - no TCP reply before timeout;
      error    - another socket/network error;
      invalid  - invalid target address.

    A refused connection still proves that the VPS/network stack is reachable,
    which is what Auto mode uses as the ICMP fallback.
    """
    if not valid_ip(ip):
        return False, "invalid"
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, int(port)), timeout=timeout
        )
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True, "ok"
    except ConnectionRefusedError:
        return True, "refused"
    except asyncio.TimeoutError:
        # The caller has server metadata and logs this as a monitoring result.
        return False, "timeout"
    except OSError:
        return False, "error"


async def tcp_probe(ip: str, port: int, timeout: int) -> bool:
    ok, _status = await tcp_probe_detailed(ip, port, timeout)
    return ok


async def probe_host(ip: str, *, method: str, port: int, timeout: int) -> tuple[bool, dict[str, str]]:
    method = method if method in {"auto", "ping", "tcp"} else "auto"
    details = {"method": method, "ping": "skip", "tcp": "skip", "port": str(port)}

    try:
        ip = await resolve_target(ip, timeout)
    except (ValueError, OSError, asyncio.TimeoutError):
        details["dns"] = "error"
        details["resolved_ip"] = ""
        return False, details
    details["resolved_ip"] = ip
    details["dns"] = "ok"

    if method in {"auto", "ping"}:
        ping_ok = await ping_probe(ip, timeout)
        details["ping"] = "ok" if ping_ok else "fail"
        if method == "ping" or ping_ok:
            # In Auto mode TCP is intentionally not executed after a successful Ping.
            # Keep the explicit 'skip' state so notifications don't claim the port failed.
            return ping_ok, details

    tcp_ok, tcp_status = await tcp_probe_detailed(ip, port, timeout)
    details["tcp"] = tcp_status
    return tcp_ok, details
