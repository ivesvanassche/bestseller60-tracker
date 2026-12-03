#!/usr/bin/env python3
"""Haalt wekelijks de Bestseller 60 (debestseller60.nl) op en houdt een totaalscore bij.

Score per week: plaats 1 krijgt evenveel punten als de lijst lang is
(Bestseller 60: 60 punten), de laatste plaats 1 punt.

Resultaat in data/:
  history.csv  -> elke week, elke notering
  totals.csv   -> totaalscore per boek (per lijst)
  books.json   -> per boek: titel, auteur, uitgever, ISBN, prijs, verschijningsdatum, omslag, Hebban-link
  site.json    -> compacte versie voor de website
"""
import csv
import datetime
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import requests

from parse_bs60 import parse_lijst, lijstweek

BASE = "https://www.debestseller60.nl"
# "pad" is het stuk achter de week in het adres, bv. /202649/fictie
# De genrelijsten staan standaard uit; zet "actief" op True om ze ook te volgen.
CHARTS = {
    "top60":      {"pad": "",           "naam": "Bestseller 60", "actief": True},
    "fictie":     {"pad": "fictie",     "naam": "Fictie",        "actief": False},
    "non-fictie": {"pad": "non-fictie", "naam": "Non-fictie",    "actief": False},
    "spanning":   {"pad": "spannend",   "naam": "Spanning",      "actief": False},
    "jeugd":      {"pad": "jeugd",      "naam": "Jeugd",         "actief": False},
    "culinair":   {"pad": "koken",      "naam": "Culinair",      "actief": False},
}
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "nl-BE,nl;q=0.9,en;q=0.7",
}
DATA = Path("data")
HISTORY = DATA / "history.csv"
TOTALS = DATA / "totals.csv"
BOOKS = DATA / "books.json"
SITE = DATA / "site.json"
HIST_FIELDS = ["week", "chart", "rank", "points", "id", "title", "author"]


class Geblokkeerd(Exception):
    """De site weigert de toegang (403)."""


def actieve_lijsten() -> dict:
    return {k: v for k, v in CHARTS.items() if v["actief"]}


def url_voor(chart: str, week: str | None = None) -> str:
    """week als '2026-W49' (of None voor de huidige lijst)."""
    pad = CHARTS[chart]["pad"]
    if not week:
        return f"{BASE}/{pad}" if pad else f"{BASE}/"
    code = week.replace("-W", "")
    return f"{BASE}/{code}/{pad}" if pad else f"{BASE}/{code}"


_sessie = requests.Session()
_sessie.headers.update(HEADERS)


def haal(url: str, tries: int = 4) -> str | None:
    geweigerd = 0
    for i in range(tries):
        wacht = 10 * (i + 1)
        try:
            r = _sessie.get(url, timeout=45)
            if r.status_code == 200:
                r.encoding = "utf-8"
                return r.text
            if r.status_code == 404:
                return None
            if r.status_code == 403:
                geweigerd += 1
                if geweigerd >= 2:
                    raise Geblokkeerd()
                wacht = 15
            elif r.status_code in (429, 503):
                wacht = 60 * (i + 1)
            print(f"    status {r.status_code}, over {wacht}s opnieuw...")
        except requests.RequestException as e:
            print(f"    fout: {type(e).__name__}, over {wacht}s opnieuw...")
        time.sleep(wacht)
    return None


def week_van_pagina(page: str) -> str | None:
    """'Week 49 - 2026' op de pagina -> '2026-W49'."""
    m = re.search(r'class="board__week">\s*Week\s+(\d{1,2})\s*-\s*(\d{4})', page)
    if m:
        return f"{m.group(2)}-W{int(m.group(1)):02d}"
    code = lijstweek(page)
    return f"{code[:4]}-W{code[4:]}" if code else None


# ---------- Opslaan ----------

def load_history() -> list[dict]:
    if not HISTORY.exists():
        return []
    with HISTORY.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_books() -> dict:
    return json.loads(BOOKS.read_text(encoding="utf-8")) if BOOKS.exists() else {}


def bewaar(nieuwe_rijen: list[dict], books: dict) -> None:
    DATA.mkdir(exist_ok=True)
    is_new = not HISTORY.exists()
    with HISTORY.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HIST_FIELDS, extrasaction="ignore")
        if is_new:
            w.writeheader()
        w.writerows(nieuwe_rijen)
    BOOKS.write_text(json.dumps(books, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
                     encoding="utf-8")


def verwerk_lijst(chart: str, week: str, rows: list[dict], books: dict) -> list[dict]:
    lengte = max(r["rank"] for r in rows)
    uit = []
    for r in rows:
        b = books.setdefault(r["id"], {})
        for k in ("title", "author", "publisher", "isbn", "price", "released", "cover", "hebban", "summary"):
            if r.get(k):
                b[k] = r[k]
        uit.append({"week": week, "chart": chart, "rank": r["rank"], "points": lengte + 1 - r["rank"],
                    "id": r["id"], "title": r["title"], "author": r["author"]})
    return uit


def write_totals(history: list[dict]) -> None:
    agg = defaultdict(lambda: {"points": 0, "weeks": 0, "best": 9999, "last_rank": "", "last_week": ""})
    for h in sorted(history, key=lambda x: x["week"]):
        a = agg[(h["chart"], h["id"])]
        a["title"], a["author"] = h["title"], h["author"]
        a["points"] += int(h["points"])
        a["weeks"] += 1
        a["best"] = min(a["best"], int(h["rank"]))
        a["last_rank"], a["last_week"] = h["rank"], h["week"]
    rows = [{"chart": c, "id": i, **a} for (c, i), a in agg.items()]
    rows.sort(key=lambda x: (x["chart"], -x["points"], x["last_week"]))
    fields = ["chart", "points", "title", "author", "weeks", "best", "last_rank", "last_week", "id"]
    DATA.mkdir(exist_ok=True)
    with TOTALS.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    write_site(history)


def write_site(history: list[dict]) -> None:
    """Compacte versie voor de website: per lijst de weken en per week de
    boek-ids op volgorde van plaats (index 0 = plaats 1)."""
    out = {"generated": datetime.date.today().isoformat(),
           "names": {k: v["naam"] for k, v in CHARTS.items()}, "charts": {}}
    per_chart: dict = {}
    for h in history:
        per_chart.setdefault(h["chart"], {}).setdefault(h["week"], {})[int(h["rank"])] = h["id"]
    for chart, weeks in per_chart.items():
        lijst = sorted(weeks)
        ranks = []
        for w in lijst:
            arr = [None] * max(weeks[w])
            for rank, bid in weeks[w].items():
                arr[rank - 1] = bid
            ranks.append(arr)
        out["charts"][chart] = {"weeks": lijst, "ranks": ranks}
    SITE.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ---------- Huidige week ----------

def main() -> int:
    DATA.mkdir(exist_ok=True)
    history = load_history()
    done = {(h["week"], h["chart"]) for h in history}
    books = load_books()
    nieuw, gelukt = [], 0

    # Eerst de hoofdlijst: die vertelt welke week de huidige is
    try:
        print("top60: ophalen ...")
        page = haal(url_voor("top60"))
    except Geblokkeerd:
        print("De site weigert de toegang vanaf deze computer (403). Stoppen.")
        return 1
    week = week_van_pagina(page or "")
    if not page or not week:
        print("  hoofdpagina niet bereikbaar of niet herkend")
        return 1

    for chart in actieve_lijsten():
        if (week, chart) in done:
            print(f"{chart}: {week} staat er al in, overgeslagen")
            gelukt += 1
            continue
        if chart != "top60":
            time.sleep(2)
            try:
                page = haal(url_voor(chart, week))
            except Geblokkeerd:
                print("De site weigert de toegang (403). Stoppen.")
                break
        rows = parse_lijst(page or "")
        pweek = week_van_pagina(page or "")
        if len(rows) < 5 or pweek != week:
            print(f"{chart}: pagina niet herkend ({len(rows)} boeken, week {pweek})")
            continue
        nieuw += verwerk_lijst(chart, week, rows, books)
        gelukt += 1
        print(f"{chart}: {week}, {len(rows)} boeken")

    if nieuw:
        bewaar(nieuw, books)
        history = load_history()
    write_totals(history)
    print(f"Klaar: {len(nieuw)} noteringen toegevoegd.")
    return 0 if gelukt else 1


if __name__ == "__main__":
    sys.exit(main())
