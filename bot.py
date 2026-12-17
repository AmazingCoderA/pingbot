#!/usr/bin/env python3
"""PingDesk Bot — a Delta Chat bot that measures the network for a chat.

Quick start (after editing the top of this file, if needed):

    python -m venv .venv
    .venv\\Scripts\\activate          # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt
    python bot.py init "DCACCOUNT:nine.testrun.org"
    python bot.py serve

The `serve` command prints a securejoin link. Open it in Delta Chat, send
/help, and the bot will answer.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from deltachat2 import (
    EventTypeError,
    EventTypeInfo,
    EventTypeSecurejoinInviterProgress,
    EventTypeWarning,
    MessageData,
    events,
)
from deltabot_cli import BotCli

from pinger import (
    DEFAULT_TARGETS,
    MAX_TARGETS,
    measure_all,
    measure_target,
    format_added,
    format_report,
    label_for,
    normalize_target,
)

APP_NAME = "pingdesk"
cli = BotCli(APP_NAME)

INTRO = """👋 I'm PingDesk, a network pulse bot.

/ping — measure the Delta Chat relay, Google and GitHub
/add example.com — add your own target
/remove example.com — remove a target
/targets — list this chat's targets
/help — this help

I probe from the server where I run, not from your phone."""

HELP = """PingDesk — network pulse in Delta Chat.

/ping
    Five HTTP probes to every target, a compact report with median,
    jitter, loss and a tiny sparkline.

/add <url>
    Add a site. Only public http(s) hosts on ports 80/443.
    Up to 8 targets per chat.

/remove <url>
    Remove a target (URL or hostname).

/targets
    Show the targets configured for this chat.

/help, /start
    Show this message.

Defaults: the Delta Chat relay (nine.testrun.org), Google and GitHub.
Everything is measured from the bot's host — not from your device."""


class Store:
    """Tiny JSON store: one list of targets per chat id."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = Lock()
        self._data = self._load()

    def _load(self) -> dict[str, list[str]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {
            str(chat_id): [str(url) for url in urls]
            for chat_id, urls in data.items()
            if isinstance(urls, list)
        }

    def targets(self, chat_id: int) -> list[str]:
        key = str(chat_id)
        with self._lock:
            urls = self._data.get(key)
            if not urls:
                urls = list(DEFAULT_TARGETS)
                self._data[key] = urls
                self._save_locked()
            return list(urls)

    def set_targets(self, chat_id: int, urls: list[str]) -> None:
        with self._lock:
            self._data[str(chat_id)] = list(urls)
            self._save_locked()

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)


STORE: Store | None = None
BUSY: set[int] = set()


def send(bot, accid: int, chat_id: int, text: str) -> None:
    bot.rpc.send_msg(accid, chat_id, MessageData(text=text))


def argument(event) -> str:
    parts = (event.msg.text or "").strip().split(maxsplit=1)
    return parts[1].strip() if len(parts) == 2 else ""


def _host_key(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


@cli.on_init
def on_init(bot, args) -> None:
    global STORE
    config_dir = Path(args.config_dir)
    config_dir.mkdir(parents=True, exist_ok=True)
    STORE = Store(config_dir / "pingdesk-bot.json")
    for accid in bot.rpc.get_all_account_ids():
        if bot.rpc.is_configured(accid):
            bot.rpc.set_config(accid, "displayname", "PingDesk")
            bot.rpc.set_config(accid, "selfstatus", "Network pulse bot · /ping · /add · /help")


@cli.on_start
def on_start(bot, _args) -> None:
    bot.logger.info("PingDesk is listening. Send /help in Delta Chat.")


@cli.on(events.RawEvent)
def log_event(bot, accid, event) -> None:
    match event:
        case EventTypeInfo():
            bot.logger.debug(event.msg)
        case EventTypeWarning():
            bot.logger.warning(event.msg)
        case EventTypeError():
            bot.logger.error(event.msg)
        case EventTypeSecurejoinInviterProgress():
            if event.progress != 1000:
                return
            try:
                contact = bot.rpc.get_contact(accid, event.contact_id)
                if contact.is_bot:
                    return
                chat_id = bot.rpc.create_chat_by_contact_id(accid, event.contact_id)
                send(bot, accid, chat_id, INTRO)
            except Exception:  # noqa: BLE001 - an intro must not break the bot
                bot.logger.exception("could not send intro")


@cli.on(events.NewMessage(command="/start"))
def cmd_start(bot, accid, event) -> None:
    send(bot, accid, event.msg.chat_id, INTRO)


@cli.on(events.NewMessage(command="/help"))
def cmd_help(bot, accid, event) -> None:
    send(bot, accid, event.msg.chat_id, HELP)


@cli.on(events.NewMessage(command="/ping"))
def cmd_ping(bot, accid, event) -> None:
    chat_id = event.msg.chat_id
    if chat_id in BUSY:
        send(bot, accid, chat_id, "⏳ Already pinging. Give me a few seconds.")
        return
    if STORE is None:
        send(bot, accid, chat_id, "Bot is not ready yet. Try again in a moment.")
        return

    targets = STORE.targets(chat_id)
    if not targets:
        send(bot, accid, chat_id, "No targets yet. Add one with /add example.com")
        return

    BUSY.add(chat_id)
    try:
        send(bot, accid, chat_id, f"🛰 Pinging {len(targets)} target(s)…")
        results = measure_all(targets)
        send(bot, accid, chat_id, format_report(results))
    except Exception:  # noqa: BLE001 - report and keep serving
        bot.logger.exception("ping failed")
        send(bot, accid, chat_id, "❌ The probes crashed. Details are in the bot log.")
    finally:
        BUSY.discard(chat_id)


@cli.on(events.NewMessage(command="/add"))
def cmd_add(bot, accid, event) -> None:
    chat_id = event.msg.chat_id
    raw = argument(event)
    if not raw:
        send(bot, accid, chat_id, "Usage: /add example.com")
        return
    if STORE is None:
        return

    try:
        url = normalize_target(raw)
    except ValueError as exc:
        send(bot, accid, chat_id, f"❌ {exc}. Use a public http(s) URL, e.g. /add example.com")
        return

    targets = STORE.targets(chat_id)
    if url in targets:
        send(bot, accid, chat_id, "That target is already on the list. /targets")
        return
    if len(targets) >= MAX_TARGETS:
        send(bot, accid, chat_id, f"Limit reached ({MAX_TARGETS}). Remove something first: /remove example.com")
        return

    targets.append(url)
    STORE.set_targets(chat_id, targets)
    send(bot, accid, chat_id, f"⏳ Checking {label_for(url)}…")
    try:
        result = measure_target(url, probes=3)
        send(bot, accid, chat_id, format_added(result))
    except Exception:  # noqa: BLE001
        bot.logger.exception("add probe failed")
        send(bot, accid, chat_id, f"➕ {label_for(url)} added. /ping will check it.")


@cli.on(events.NewMessage(command="/remove"))
def cmd_remove(bot, accid, event) -> None:
    chat_id = event.msg.chat_id
    raw = argument(event)
    if not raw:
        send(bot, accid, chat_id, "Usage: /remove example.com")
        return
    if STORE is None:
        return

    targets = STORE.targets(chat_id)
    try:
        wanted = normalize_target(raw, check_dns=False)
    except ValueError:
        wanted = raw

    matches = [url for url in targets if url == wanted]
    if not matches:
        wanted_host = _host_key(wanted)
        matches = [url for url in targets if _host_key(url) == wanted_host]
    if not matches:
        send(bot, accid, chat_id, "Not found. /targets shows the current list.")
        return

    remaining = [url for url in targets if url not in matches]
    STORE.set_targets(chat_id, remaining)
    send(
        bot,
        accid,
        chat_id,
        f"🗑 Removed {label_for(matches[0])}. {len(remaining)} target(s) left.",
    )


@cli.on(events.NewMessage(command="/targets"))
def cmd_targets(bot, accid, event) -> None:
    if STORE is None:
        return
    chat_id = event.msg.chat_id
    targets = STORE.targets(chat_id)
    lines = [f"🎯 Targets ({len(targets)}/{MAX_TARGETS}):"]
    for index, url in enumerate(targets, start=1):
        lines.append(f"{index}. {label_for(url)} — {url}")
    lines.append("")
    lines.append("Add: /add example.com · Check: /ping")
    send(bot, accid, chat_id, "\n".join(lines))


@cli.on(events.NewMessage(is_info=False))
def unknown_command(bot, accid, event) -> None:
    command = event.command
    if not command or bot.has_command(command):
        return
    send(bot, accid, event.msg.chat_id, "Unknown command. Try /help")


if __name__ == "__main__":
    try:
        cli.start()
    except KeyboardInterrupt:
        pass
