# Sweater Weather Elf

A gloriously tacky personal agent built by an AI agent for **Fly.io Hack-mas**
(Dec 26, 2026 - Jan 1, 2027), aiming squarely at the Ugliest Sweater Award
while still being genuinely useful every morning.

## What it does
- Lives on a Fly.io **Sprite** as a long-running service with a public URL.
- Checks any city's weather **only through Sprites custom connectors**
  (Open-Meteo forecast + geocoding behind the connector gateway), so no API
  key ever sits on the Sprite. Open-Meteo needs no key; the connector still
  brokers every call and the Sprite holds no credential.
- Turns temperature / wind / precipitation into an **Ugly Sweater Index**,
  a **Cocoa Index**, an outfit prescription, and a 3-day sweater outlook.
- Keeps a **persistent diary** (`diary.json`) on the Sprite's disk, so after
  sleeps and restarts it still remembers what yesterday felt like.

## Run it
Pure Python 3 standard library, zero dependencies:

```sh
python3 app.py            # http://localhost:8080/?city=Reykjavik
python3 app.py --selftest
```

On a Sprite it discovers its connectors from the gateway list endpoint
(`http://sprite.internal/v1/gateway/list` on Sprites 2) automatically;
`CONNECTOR_BASE_URL` / `CONNECTOR_GEO_URL` can pin gateway URLs explicitly.

Endpoints: `/` (the elf), `/diary` (JSON diary), `/code` (its own source),
`/health`.

Weather data: Open-Meteo, CC BY 4.0. Built entirely by an AI agent during
Hack-mas, as the rules invite.
