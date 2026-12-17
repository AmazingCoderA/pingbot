# PingDesk Bot — a Delta Chat bot

[![CI](https://github.com/AmazingCoderA/pingbot/actions/workflows/ci.yml/badge.svg)](https://github.com/AmazingCoderA/pingbot/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square)](https://www.python.org/)
[![license](https://img.shields.io/github/license/AmazingCoderA/pingbot?style=flat-square)](LICENSE)

**PingDesk Bot is a bot for [Delta Chat](https://delta.chat).** It pings the Delta
Chat relay, Google, GitHub and any site you add, then posts a compact report into
the chat.

It is a standalone example: standard-library probes in `pinger.py`, the Delta Chat
wiring in `bot.py`, and no database beyond a JSON file.

![chat simulation](docs/simulation.png)

## What it looks like

```text
You: /ping

PingDesk Bot:
🛰 PingDesk · 04:08:31
2/3 online · median 173 ms · loss 33%

🔴 Delta Chat relay · unreachable (timeout)
🟢 Google · 141 ms · jitter 72 · loss 0%
🟡 GitHub · 205 ms · jitter 68 · loss 0%

HTTP round-trip from the bot host, not ICMP.
```

`python simulate.py` renders the same conversation against live hosts and writes
`docs/simulation.html`.

## Requirements

- Python **3.11+** (tested on 3.14; `deltabot-cli` uses `enum.StrEnum`);
- a chatmail address (no phone number): create one at
  [nine.testrun.org](https://nine.testrun.org) or any
  [chatmail relay](https://chatmail.at/relays);
- `deltabot-cli` (installs `deltachat2` and the Delta Chat core).

## Install

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 1. Create the bot account

```bash
python bot.py init "DCACCOUNT:nine.testrun.org"
```

The `DCACCOUNT:` form creates a random chatmail profile automatically — no email
password and no phone number. You can also use an existing mailbox:

```bash
python bot.py init bot@example.org "mail-password"
```

### 2. Start it

```bash
python bot.py serve
```

The first run prints a **securejoin link**:

```text
Listening at: DCACCOUNT:...
```

Open it in Delta Chat (or `python bot.py link` later to print it again), scan the
QR, and send `/help`.

The bot's own admin group (for future admin commands) is available with:

```bash
python bot.py admin
```

Don't share that link: everyone who joins becomes an admin.

## Commands

| Command | Action |
| --- | --- |
| `/ping` | 5 HTTP probes per target, then a report |
| `/add example.com` | add a public http(s) target (max 8 per chat) |
| `/remove example.com` | remove a target by URL or host |
| `/targets` | list the targets of this chat |
| `/help`, `/start` | help |

Defaults: `https://nine.testrun.org/`, Google and GitHub. Each chat/group has its
own target list, stored in `pingdesk-bot.json` in the CLI config directory.

## How the probes work

- `fetch`-equivalent via `urllib`, GET, no body read → time to response headers;
- 5 probes per target, 120 ms gap, 3 s timeout;
- a target is marked down after two failed probes (no 15-second waits);
- median / min / avg / jitter / loss;
- targets are probed in parallel (up to 6 at once);
- **HTTP round-trip, not ICMP**;
- measurements happen on the **bot's host**, not on the user's phone.

### SSRF guard

A bot is a server-side HTTP client, so `/add http://127.0.0.1:...` must never be
allowed. `normalize_target()` resolves the host and rejects non-public addresses,
credentials in the URL, and ports other than 80/443. DNS rebinding is still a
residual risk; for a hostile-user deployment, pin the resolved IP in the HTTP
connection as well.

## Can the bot run without a relay?

**The bot process does not live on a relay.** A relay is only the mailbox and
transport; the bot is an ordinary Delta Chat client that connects **outbound** to
IMAP/SMTP. It can run on a VPS, a Raspberry Pi, or a home server behind NAT — no
port forwarding is needed for the bot itself.

You still need a mailbox **somewhere**, though. There is no way to run a
store-and-forward Delta Chat bot with no server at all: it must be able to receive
messages while you are offline.

| Account lives on | What you run | Requirements | Trade-offs |
| --- | --- | --- | --- |
| **Public chatmail relay** (recommended) | Bot only | Python 3.11+, persistent config dir, outbound 993/465/443 | Easiest: instant address, no phone, bot-friendly, zero metadata. Some relays are blocked in some regions. |
| **Self-hosted chatmail relay** | Relay + bot | Debian 12 VPS, domain, DNS, inbound 25/465/587/993/443; ~1 GB RAM, 10 GB disk | Full control and your own domain. `cmdeploy` automates it; needs maintenance and a clean IP with port 25. |
| **Classic email** | Bot only | IMAP/SMTP mailbox with a password/app password; address used **exclusively** by chatmail clients | No relay setup, but no push, possible provider rate limits/scans, and Delta Chat's own FAQ warns against mixing it with webmail/classic apps. |
| **No mailbox / P2P only** | — | — | Not possible for a bot today. |

Notes from the documentation:

- a relay happily runs on low-end hardware, but a **public** relay needs a public
  IP and inbound SMTP port 25 (many home ISPs block it), so a cheap VPS is usually
  easier than a home box;
- the bot itself only needs outbound access, so a Raspberry Pi behind NAT is fine;
- self-hosted relays can also be deployed with **Docker** (experimental), and
  IP-only mode exists for private/lab setups (self-signed TLS, no DKIM);
- users do **not** need to be on the same relay: chatmail relays federate, so a
  bot on relay A can chat with users on relay B;
- classic email addresses work, but only if nothing else uses that address — see
  the Delta Chat FAQ on classic mail as relay.

Recommended setup: **public chatmail address + bot on a small VPS or Raspberry
Pi**. Self-host the relay only if you specifically want your own domain and full
control.

A bot-only box is tiny: 1 vCPU / 256–512 MB / a few GB disk is enough for this
project. A real VPS with a permanent IPv4 starts at **~221–299 ₽/month**
(Dec 2026); a **50 ₽/month VPS does not exist** — 149 ₽ headlines usually exclude
a permanent IPv4, and 50 ₽ offers are shared hosting or first-month promos. See
[HOSTING.md](HOSTING.md) for verified plans and a 512 MB note.

## Fly.io — no VPS at all

If you don't want to manage a server, Fly.io runs the same public Docker image as
a single always-on Machine with a volume. A 512 MB Machine + 1 GB volume costs
about **$3.86–4.47/month**, which is covered by the Free plan's **$5 monthly
credit** (card required). See [HOSTING.md](HOSTING.md) for the exact steps.

The included [`fly.toml`](fly.toml) is ready; change the global `app` name, then:

```bash
fly auth login
fly apps create pingdesk-bot-1234
fly volumes create pingbot_data --region fra --size 1 --app pingdesk-bot-1234
fly machine run --rm --app pingdesk-bot-1234 --region fra \
  --volume pingbot_data:/data \
  ghcr.io/amazingcodera/pingbot:latest init "DCACCOUNT:<reachable-relay>"
fly deploy --app pingdesk-bot-1234
```

`/data` keeps the account and targets. No ports are exposed.

## Docker

The image is published to GitHub Container Registry:

```bash
docker pull ghcr.io/amazingcodera/pingbot:latest
```

With the included `docker-compose.yml`:

```bash
# 1. Create the bot account once; the volume keeps it.
docker compose run --rm bot init "DCACCOUNT:nine.testrun.org"

# 2. Run it in the background.
docker compose up -d
docker compose logs -f
```

No ports need to be published. State lives in the `pingbot-data` volume. To use
an existing mailbox:

```bash
docker compose run --rm bot init bot@example.org "mail-password"
```

The published image is **linux/amd64**. On a Raspberry Pi (arm64) build it
locally — the `deltachat-rpc-server` wheels include aarch64/armv7:

```bash
docker build -t ghcr.io/amazingcodera/pingbot:latest .
docker compose up -d
```


## Deploy

A minimal systemd unit:

```ini
[Unit]
Description=PingDesk Delta Chat bot
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/pingbot
ExecStart=/opt/pingbot/.venv/bin/python bot.py serve
Restart=always
RestartSec=5
User=pingbot

[Install]
WantedBy=multi-user.target
```

Use a persistent volume for the CLI config directory (`python bot.py --config-dir`
or the default per-user config dir), otherwise the account is recreated on every
deploy. `python bot.py export backup/` makes a backup.

## Files

```text
bot.py           command handlers, per-chat JSON store, Delta Chat wiring
pinger.py        validation, probes, statistics, report formatting
simulate.py      scripted chat transcript + HTML preview (real probes)
Dockerfile       image used by compose and Fly.io
fly.toml         ready-made Fly.io worker config (512 MB + volume)
requirements.txt
docs/            generated chat preview
```
