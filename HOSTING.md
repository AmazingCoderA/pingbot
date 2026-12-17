# Hosting PingDesk Bot (for Delta Chat)

Prices checked on **17 December 2026** for monthly billing, one public IPv4,
Russia/Germany. They change often — verify before paying.

## The honest answer about 50 ₽/month

If by “50 ₽” you mean **container hosting, not a VPS**, there is one genuinely
cheap option: **Fly.io**. It runs the published Docker image, needs no VPS, and
its Free plan includes **$5 of usage per month** once you add a card:

| Fly.io item | Monthly |
| --- | ---: |
| `shared-cpu-1x` 512 MB Machine | ~$3.69–4.30 |
| 1 GB volume for `/data` | $0.15 |
| 1 GB outbound traffic | ~$0.02 |
| **Total** | **~$3.86–4.47** |
| **Covered by Free plan credit** | **$5.00 → effectively 0 ₽** |

This is the “they give you a container and that's it” model: you push the image,
Fly keeps one Machine running 24/7 and mounts a volume. A card is required for
the $5/month credit; without a card you only get $1 (not enough). If you exceed
$5, normal pay-as-you-go rates apply. There is no public port — the bot only
needs outbound IMAP/SMTP.

I could not find a real **VPS** for 50 ₽/month, though. The realistic minimum
with a permanent IPv4 is about **221–299 ₽/month**. RUVDS advertises “from 149
₽”, but its IPv4 address is free only for the first month — after that you land
near 219–299 ₽. A 50 ₽ VPS is not a thing in Dec 2026.

| Provider | Plan | Specs | Price | Notes |
| --- | --- | --- | --- | --- |
| **RUVDS** | Старт | 1 vCPU · 512 MB · 10 GB HDD | **149 ₽/mo headline** | IPv4 is free only the first month; after that the realistic price is ~219–299 ₽ with a permanent IPv4. 3-day test |
| **IT-GARAGE** | DEs-PROMO | 1 vCPU · 1 GB · 10 GB SSD | **221 ₽/mo** | Germany promo, IPv4 included |
| **F3 Cloud** | DE-Promo | 1 vCPU · 1 GB · 10 GB NVMe | **229 ₽/mo** | Germany, 1-day test |
| **FirstVDS** | Прогрев (SSD) | 1 vCPU · 1 GB · 15 GB SSD | **299–419 ₽/mo** | Russia, IPv4 included; price depends on the current promo |
| **4VPS** | RU-cx01 | 1 vCPU · 1 GB · 10 GB NVMe | **590 ₽/mo** | Russia, verified on the live page |

Sources: [vpsindex.ru/deshevye](https://vpsindex.ru/deshevye) and
[vpsindex.ru/tarify](https://vpsindex.ru/tarify) (aggregator, updated
23 Nov 2026), provider pages.

A 50 ₽ offer is usually:

- **shared hosting** (no root, no Docker, no long-running Python process);
- a **first-month promo** (then the regular price is 3–8× higher);
- a yearly prepaid foreign VPS deal, which comes out to ~70–110 ₽/month — closer,
  but still not 50 ₽ and usually needs a foreign card/crypto.

**Free alternatives:** Oracle Cloud Always Free (ARM, 0 ₽, if you can sign up and
get capacity), a Raspberry Pi at home (0 ₽/month, electricity only), or the VPS
you already have.

## Fly.io (container, effectively free)

Fly.io is the closest thing to “they give you a Docker container and that's it”.
No VPS, no inbound ports; one always-on Machine with a persistent volume.

1. Change `app = "pingdesk-bot"` in [`fly.toml`](fly.toml) to a globally unique
   name.
2. Create the app and a 1 GB volume:

```bash
fly auth login
fly apps create pingdesk-bot-1234
fly volumes create pingbot_data --region fra --size 1 --app pingdesk-bot-1234
```

3. Initialize the Delta Chat account **before** the first deploy. The one-off
   Machine mounts the same volume, runs `init`, and exits:

```bash
fly machine run --rm --app pingdesk-bot-1234 --region fra \
  --volume pingbot_data:/data \
  ghcr.io/amazingcodera/pingbot:latest init "DCACCOUNT:<reachable-relay>"
```

4. Deploy:

```bash
fly deploy --app pingdesk-bot-1234
fly logs --app pingdesk-bot-1234
```

`serve` prints the securejoin link in the logs. No `http_service` is defined; the
Machine is a worker.

Cost: 512 MB Machine ~$3.69–4.30 + 1 GB volume $0.15 + traffic ≈ **$3.86–4.47**,
covered by the Free plan's **$5/month credit** (card required). If the app grows
beyond $5, normal usage rates apply. `fly.toml` already sets 512 MB and
`swap_size_mb = 512`.



- 1 vCPU;
- **512 MB RAM** is enough for a bare Python process, but **1 GB is safer** with
  Docker + Delta Chat core + SQLite;
- 5–10 GB disk;
- outbound 443/465/993. **No inbound ports.**
- a persistent directory/volume for `/data` (account database, state).

For ~299 ₽/month (FirstVDS 1 GB) the bot has comfortable headroom. RUVDS 512 MB
at 219 ₽ will likely work too, but add swap and watch `docker stats`.

## Deploy on such a VPS

```bash
# Debian/Ubuntu, Docker installed
git clone https://github.com/AmazingCoderA/pingbot
cd pingbot

docker compose pull
docker compose run --rm bot init "DCACCOUNT:<reachable-relay>"
docker compose up -d
docker compose logs -f
```

`serve` prints the securejoin link in the logs. Open it in Delta Chat, send
`/help`.

If the provider is a 512 MB box, add 1 GB swap first:

```bash
fallocate -l 1G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

## What about a self-hosted chatmail relay?

A relay is a different workload: Postfix, Dovecot, Nginx, TLS, DNS, DKIM, TURN,
and **inbound port 25**. 1 GB RAM is the documented minimum; 512 MB is tight.
The same 219–299 ₽ VPS might run it for a few users, but only if the provider
allows port 25 and you have a domain (~200–1000 ₽/year) and clean IP reputation.
For a bot, a **public chatmail account is free**, so self-hosting is unnecessary.
