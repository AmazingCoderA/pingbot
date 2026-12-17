#!/usr/bin/env python3
"""PingDesk core: standard-library HTTP probes, validation and chat reports.

This module has no Delta Chat dependencies, so it can be tested and reused by
the bot, by the simulation script, or by any other frontend.
"""

from __future__ import annotations

import ipaddress
import re
import socket
import ssl
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

DEFAULT_TARGETS = (
    "https://nine.testrun.org/",
    "https://www.google.com/generate_204",
    "https://github.com/",
)

MAX_TARGETS = 8
DEFAULT_PROBES = 5
DEFAULT_TIMEOUT = 3.0
PROBE_GAP = 0.12

KNOWN_LABELS = {
    "nine.testrun.org": "Delta Chat relay",
    "delta.chat": "Delta Chat",
    "chatmail.at": "Chatmail",
    "google.com": "Google",
    "github.com": "GitHub",
    "cloudflare.com": "Cloudflare",
    "wikipedia.org": "Wikipedia",
    "example.com": "Example",
}

USER_AGENT = "PingDeskBot/1.0 (+https://github.com/AmazingCoderA/pingdesk)"


class ProbeFailed(Exception):
    """A single probe did not produce a usable HTTP response."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class TargetResult:
    url: str
    label: str
    samples: list[float | None]
    median: float | None
    minimum: float | None
    average: float | None
    jitter: float | None
    loss: float
    ok: int
    status: str
    reason: str | None = None


def label_for(url: str) -> str:
    host = (urlsplit(url).hostname or url).lower()
    if host.startswith("www."):
        host = host[4:]
    return KNOWN_LABELS.get(host, host)


def normalize_target(raw: str, *, check_dns: bool = True) -> str:
    """Return a safe, canonical http(s) URL or raise ValueError.

    Besides tidying user input this blocks the classic SSRF targets: loopback,
    RFC1918, link-local, metadata services and non-standard ports. A bot runs
    on someone's server, so ``/add http://127.0.0.1:8080`` must not be allowed.
    """

    value = str(raw or "").strip()
    if not value:
        raise ValueError("empty URL")
    if value.startswith("//"):
        value = "https:" + value
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
        value = "https://" + value

    parts = urlsplit(value)
    if parts.scheme not in ("http", "https"):
        raise ValueError("only http:// and https:// are supported")
    if parts.username or parts.password:
        raise ValueError("credentials in URLs are not allowed")
    host = parts.hostname
    if not host:
        raise ValueError("no hostname")
    try:
        port = parts.port
    except ValueError as exc:
        raise ValueError("invalid port") from exc
    if port not in (None, 80, 443):
        raise ValueError("only ports 80 and 443 are allowed")

    try:
        ascii_host = host.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("invalid hostname") from exc
    if ascii_host == "localhost" or ascii_host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("private hostnames are not allowed")

    if check_dns:
        try:
            infos = socket.getaddrinfo(
                ascii_host,
                port or (443 if parts.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except socket.gaierror as exc:
            raise ValueError("hostname does not resolve") from exc
        for info in infos:
            ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
            if not ip.is_global:
                raise ValueError("host resolves to a private or reserved address")

    netloc = f"[{ascii_host}]" if ":" in ascii_host else ascii_host
    if port:
        netloc += f":{port}"
    return urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, ""))


def probe_once(url: str, timeout: float = DEFAULT_TIMEOUT) -> float:
    """Measure one HTTP round-trip in milliseconds (time to response headers)."""

    request = Request(
        url,
        method="GET",
        headers={
            "User-Agent": USER_AGENT,
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Connection": "close",
        },
    )
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=timeout):
            pass
        return (time.perf_counter() - started) * 1000
    except HTTPError as exc:
        # A 4xx/5xx still means the host answered.
        exc.close()
        return (time.perf_counter() - started) * 1000
    except (TimeoutError, socket.timeout) as exc:
        raise ProbeFailed("timeout") from exc
    except URLError as exc:
        if isinstance(exc.reason, (TimeoutError, socket.timeout)):
            raise ProbeFailed("timeout") from exc
        if isinstance(exc.reason, ssl.SSLError):
            raise ProbeFailed("tls") from exc
        if isinstance(exc.reason, socket.gaierror):
            raise ProbeFailed("dns") from exc
        raise ProbeFailed("network") from exc
    except ssl.SSLError as exc:
        raise ProbeFailed("tls") from exc
    except Exception as exc:  # noqa: BLE001 - a probe must never kill the bot
        raise ProbeFailed("error") from exc


def measure_target(
    url: str,
    probes: int = DEFAULT_PROBES,
    timeout: float = DEFAULT_TIMEOUT,
) -> TargetResult:
    samples: list[float | None] = []
    failures = 0
    reason: str | None = None

    for index in range(probes):
        if index:
            time.sleep(PROBE_GAP)
        try:
            samples.append(round(probe_once(url, timeout=timeout), 1))
        except ProbeFailed as exc:
            samples.append(None)
            reason = exc.reason
            failures += 1
        if failures >= 2:
            # Don't make users wait 15 seconds for a dead host.
            break

    successful = [value for value in samples if value is not None]
    median = statistics.median(successful) if successful else None
    loss = (len(samples) - len(successful)) / len(samples) if samples else 1.0

    if not successful:
        status = "down"
    elif loss >= 0.4:
        status = "flaky"
    elif median is not None and median < 200:
        status = "good"
    elif median is not None and median < 500:
        status = "fair"
    else:
        status = "slow"

    return TargetResult(
        url=url,
        label=label_for(url),
        samples=samples,
        median=median,
        minimum=min(successful) if successful else None,
        average=sum(successful) / len(successful) if successful else None,
        jitter=_jitter(successful),
        loss=loss,
        ok=len(successful),
        status=status,
        reason=None if successful else reason,
    )


def measure_all(targets: list[str], probes: int = DEFAULT_PROBES) -> list[TargetResult]:
    if not targets:
        return []
    workers = min(6, len(targets))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda url: measure_target(url, probes=probes), targets))


def _jitter(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    return sum(abs(b - a) for a, b in zip(values, values[1:])) / (len(values) - 1)


def _number(value: float | None, decimals: int = 0) -> str:
    if value is None:
        return "—"
    if value >= 10:
        return f"{value:.0f}"
    return f"{value:.{decimals}f}"


def _emoji(result: TargetResult) -> str:
    if result.status == "good":
        return "🟢"
    if result.status == "fair":
        return "🟡"
    if result.status in ("slow", "flaky"):
        return "🟠"
    return "🔴"


def _reason(reason: str | None) -> str:
    return {
        "timeout": "timeout",
        "dns": "DNS failed",
        "network": "no route",
        "tls": "TLS failed",
        "error": "failed",
    }.get(reason or "", reason or "failed")


def format_report(results: list[TargetResult], *, title: str = "PingDesk") -> str:
    if not results:
        return "No targets yet. Add one with /add example.com"

    online = [result for result in results if result.ok]
    medians = [result.median for result in online if result.median is not None]
    average_loss = sum(result.loss for result in results) / len(results)

    lines = [
        f"🛰 {title} · {time.strftime('%H:%M:%S')}",
        f"{len(online)}/{len(results)} online · "
        f"median {_number(statistics.median(medians)) if medians else '—'} ms · "
        f"loss {average_loss * 100:.0f}%",
        "",
    ]
    for result in results:
        if result.ok:
            lines.append(
                f"{_emoji(result)} {result.label} · {_number(result.median)} ms · "
                f"jitter {_number(result.jitter, 1)} · loss {result.loss * 100:.0f}%"
            )
        else:
            lines.append(f"🔴 {result.label} · unreachable ({_reason(result.reason)})")
    lines += ["", "HTTP round-trip from the bot host, not ICMP."]
    return "\n".join(lines)


def format_added(result: TargetResult) -> str:
    if result.ok:
        return (
            f"➕ {result.label} added · quick check {_number(result.median)} ms "
            f"({_emoji(result)}). Send /ping to check all targets."
        )
    return f"➕ {result.label} added, but it is unreachable ({_reason(result.reason)})."
