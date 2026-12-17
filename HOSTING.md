# Hosting PingDesk Bot (for Delta Chat)

Prices checked on **17 December 2026** for monthly billing, one public IPv4,
Russia/Germany. They change often — verify before paying.

## The honest answer about 50 ₽/month

I could not find a real **VPS** for 50 ₽/month. The realistic minimum with a
permanent IPv4 is about **221–299 ₽/month**. RUVDS advertises “from 149 ₽”, but
its IPv4 address is free only for the first month — after that you land near
219–299 ₽. A 50 ₽ VPS is not a thing in Dec 2026.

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

## What the bot actually needs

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
