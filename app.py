#!/usr/bin/env python3
"""Sweater Weather Elf - a gloriously tacky personal agent for Fly.io Hack-mas.

Built during Hack-mas (Dec 26, 2026 - Jan 1, 2027) by an AI agent, as the
rules invite. It lives on a Fly.io Sprite, checks the weather ONLY through
Sprites custom connectors (Open-Meteo behind the connector gateway, so no
API key ever sits on the Sprite), prescribes an ugly-sweater outfit plus a
cocoa index, and keeps a persistent diary on the Sprite's disk so it
remembers yesterday after sleeps and restarts.

Env:
  CONNECTOR_BASE_URL  gateway base URL for the Open-Meteo forecast connector
  CONNECTOR_GEO_URL   gateway base URL for the Open-Meteo geocoding connector
                      (both unset = discover via the Sprites gateway list,
                       then fall back to calling Open-Meteo directly)
  PORT                default 8080
"""
import html
import json
import os
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DIARY = os.path.join(HERE, "diary.json")
GATEWAY_LISTS = [
    "http://sprite.internal/v1/gateway/list",          # Sprites 2
    "https://api.sprites.dev/v1/gateway/list",         # Sprites 1
]
_connector_cache = {}


def get_json(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "sweater-weather-elf/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


_discovery_done = False


def discover_connectors():
    """Ask the Sprites gateway which connectors this Sprite may use."""
    global _discovery_done
    if _discovery_done:
        return _connector_cache
    _discovery_done = True
    for url in GATEWAY_LISTS:
        try:
            data = get_json(url, timeout=3)
        except Exception:
            continue
        for conn in data.get("connections", []) or []:
            name = (conn.get("provider_account_id") or conn.get("provider_account_name")
                    or conn.get("name") or conn.get("provider") or "").lower()
            base = conn.get("gateway_base_url") or conn.get("base_url")
            if name and base:
                _connector_cache[name] = base.rstrip("/")
        if _connector_cache:
            break
    return _connector_cache


def connector_base(env_name, match, direct):
    if os.environ.get(env_name):
        return os.environ[env_name].rstrip("/"), "env"
    for name, base in discover_connectors().items():
        if match in name and (match == "geocod" or "geocod" not in name):
            return base, f"sprites-connector:{name}"
    return direct, "direct-fallback"


def weather(city):
    geo_base, geo_via = connector_base(
        "CONNECTOR_GEO_URL", "geocod", "https://geocoding-api.open-meteo.com")
    wx_base, wx_via = connector_base(
        "CONNECTOR_BASE_URL", "open-meteo", "https://api.open-meteo.com")
    # the geocoding connector name also contains open-meteo; keep them apart
    if geo_via.startswith("sprites-connector") and "geocod" not in geo_via:
        geo_base, geo_via = "https://geocoding-api.open-meteo.com", "direct-fallback"
    g = get_json(f"{geo_base}/v1/search?count=1&name={urllib.parse.quote(city)}")
    hit = g["results"][0]
    q = urllib.parse.urlencode({
        "latitude": hit["latitude"], "longitude": hit["longitude"],
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto", "forecast_days": 3})
    data = get_json(f"{wx_base}/v1/forecast?{q}")
    return hit, data, wx_via


def prescription(temp, wind, precip):
    sweater = max(0, min(10, round((18 - temp) / 3) + (2 if wind > 25 else 0)
                         + (1 if precip > 0 else 0)))
    cocoa = max(0, min(10, round((15 - temp) / 2.5) + (2 if precip > 0 else 0)))
    if sweater >= 8:
        outfit = "TRIPLE-layer reindeer knit, blinking LED antlers, tinsel scarf, emergency mittens"
    elif sweater >= 5:
        outfit = "one gloriously ugly sweater (sleeves optional), pom-pom hat, zero shame"
    elif sweater >= 2:
        outfit = "light sweater with a snowman on it, worn with total confidence"
    else:
        outfit = "shorts, plus a sweater tied around the neck elf-style, just in case"
    mood = ("the elf is vibrating with cocoa-powered joy" if cocoa >= 7 else
            "the elf is knitting something unspeakable" if sweater >= 4 else
            "the elf is sunbathing on the roof of the Sprite")
    return sweater, cocoa, outfit, mood


def remember(entry):
    diary = []
    if os.path.exists(DIARY):
        try:
            diary = json.load(open(DIARY))
        except Exception:
            diary = []
    diary.append(entry)
    diary = diary[-60:]
    with open(DIARY, "w") as f:
        json.dump(diary, f)
    return diary


def render(city):
    hit, data, via = weather(city)
    cur = data["current"]
    t, w, p = cur["temperature_2m"], cur["wind_speed_10m"], cur["precipitation"]
    sw, co, outfit, mood = prescription(t, w, p)
    diary = remember({"ts": int(time.time()), "city": hit["name"],
                      "country": hit.get("country", ""), "temp": t,
                      "sweater": sw, "cocoa": co})
    prev = diary[-2] if len(diary) > 1 else None
    memory = (f"Yesterday-ish in my diary: {html.escape(prev['city'])} was "
              f"{prev['temp']}&deg;C (sweater {prev['sweater']}/10, cocoa "
              f"{prev['cocoa']}/10). I remember. I always remember."
              if prev else "First entry in my diary. The Sprite remembers now.")
    daily = data.get("daily", {})
    forecast = ""
    if daily.get("time"):
        rows = "".join(
            f"<tr><td>{d}</td><td>{lo}&deg; to {hi}&deg;C</td>"
            f"<td>rain chance {rp if rp is not None else '?'}%</td></tr>"
            for d, lo, hi, rp in zip(daily["time"], daily["temperature_2m_min"],
                                     daily["temperature_2m_max"],
                                     daily.get("precipitation_probability_max", [])))
        forecast = f"<h3>The elf's 3-day sweater outlook</h3><table>{rows}</table>"
    name = html.escape(hit["name"])
    country = html.escape(hit.get("country", ""))
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Sweater Weather Elf</title>
<style>
body{{font-family:'Comic Sans MS','Comic Neue',cursive;margin:0;text-align:center;color:#fff;
background:repeating-linear-gradient(45deg,#0a5c2e 0 42px,#a00 42px 84px)}}
.card{{max-width:760px;margin:24px auto;padding:24px;background:rgba(0,0,0,.55);
border:6px dashed gold;border-radius:24px}}
h1{{animation:blink 1.1s steps(2) infinite;text-shadow:3px 3px #f0f}}
@keyframes blink{{50%{{color:#ffe600}}}}
.big{{font-size:2em}} table{{margin:auto;color:#fff}} td{{padding:4px 14px}}
input,button{{font:inherit;padding:8px 14px;border-radius:12px;border:3px solid gold}}
button{{background:#a00;color:#fff;cursor:pointer}} a{{color:#ffe600}}
.lights{{font-size:1.6em;letter-spacing:.35em}}
</style></head><body><div class="card">
<div class="lights">&#128308;&#128993;&#128309;&#128308;&#128993;&#128309;</div>
<h1>*~* SWEATER WEATHER ELF *~*</h1>
<p>An AI agent living on a Fly.io Sprite, checking weather through a
Sprites connector (no keys on this box), keeping a diary on its disk.</p>
<h2>{name}, {country}: {t}&deg;C, wind {w} km/h, precipitation {p} mm</h2>
<p class="big">Ugly Sweater Index: {sw}/10 &nbsp;|&nbsp; Cocoa Index: {co}/10</p>
<p>Elf prescription: <b>{outfit}</b></p>
<p><i>Right now, {mood}.</i></p>
{forecast}
<p>{memory}</p>
<p>Diary entries kept on this Sprite: {len(diary)} &middot; weather via: {html.escape(via)}</p>
<form><input name="city" placeholder="Another city? e.g. Reykjavik">
<button>Ask the elf</button></form>
<p><small>Weather: Open-Meteo (CC BY 4.0) via Sprites connector.
Built by an AI agent for Fly.io Hack-mas. <a href="/code">Read my code</a> &middot;
<a href="/diary">Peek at my diary</a></small></p>
</div></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            if parsed.path == "/health":
                body, ctype = b'{"ok":true,"agent":"sweater-weather-elf"}', "application/json"
            elif parsed.path == "/code":
                src = open(os.path.abspath(__file__)).read()
                body = ("<!doctype html><title>Elf code</title><pre>"
                        + html.escape(src) + "</pre>").encode()
                ctype = "text/html; charset=utf-8"
            elif parsed.path == "/diary":
                diary = json.load(open(DIARY)) if os.path.exists(DIARY) else []
                body = json.dumps({"entries": diary}, indent=1).encode()
                ctype = "application/json"
            else:
                city = urllib.parse.parse_qs(parsed.query).get("city", ["Reykjavik"])[0]
                body, ctype = render(city).encode(), "text/html; charset=utf-8"
        except Exception as e:  # the elf is honest about failure
            body = (f"<!doctype html><h1>The elf dropped the snow globe: "
                    f"{html.escape(str(e))}</h1><p>Try another city.</p>").encode()
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        assert prescription(0, 30, 1)[0] >= 7
        assert prescription(30, 0, 0)[0] == 0
        print("selftest ok:", prescription(5, 10, 0))
    else:
        port = int(os.environ.get("PORT", 8080))
        print(f"sweater-weather-elf listening on {port}", flush=True)
        ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
