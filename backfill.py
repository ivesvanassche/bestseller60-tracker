#!/usr/bin/env python3
"""Haalt oude weken van de Bestseller 60 op uit het archief van debestseller60.nl
(dat gaat terug tot 2003).

Gebruik:  python backfill.py --van 2015 --tot 2016          (hele jaren)
          python backfill.py --van 2015-03 --tot 2015-05    (per maand)
          python backfill.py --van 2015 --tot 2015 --lijsten top60,fictie
Weken die al in history.csv staan worden overgeslagen, dus je kunt
het script gerust meerdere keren draaien.
"""
import argparse
import calendar
import datetime
import re
import sys
import time

from bestseller60 import (
    Geblokkeerd, CHARTS, actieve_lijsten, url_voor, haal, week_van_pagina,
    parse_lijst, load_history, load_books, bewaar, verwerk_lijst, write_totals,
)

PAUZE = 2               # seconden tussen pagina's
MAX_MISLUKT_OP_RIJ = 5  # daarna stoppen: de site is tijdelijk niet bereikbaar


def periode(tekst: str, einde: bool) -> datetime.date:
    m = re.fullmatch(r"\s*(\d{4})(?:-(\d{1,2}))?\s*", tekst or "")
    if not m or (m.group(2) and not 1 <= int(m.group(2)) <= 12):
        raise SystemExit(f"Ongeldige periode '{tekst}'. Gebruik een jaar (2015) of jaar-maand (2015-03).")
    j = int(m.group(1))
    if m.group(2):
        mnd = int(m.group(2))
        return datetime.date(j, mnd, calendar.monthrange(j, mnd)[1] if einde else 1)
    return datetime.date(j, 12, 31) if einde else datetime.date(j, 1, 1)


def weken(van: datetime.date, tot: datetime.date) -> list[str]:
    """Alle ISO-weken waarvan de donderdag in de periode valt, als '2015-W03'."""
    d = van + datetime.timedelta(days=(3 - van.weekday()) % 7)   # eerste donderdag
    uit = []
    while d <= tot:
        j, w, _ = d.isocalendar()
        uit.append(f"{j}-W{w:02d}")
        d += datetime.timedelta(days=7)
    return uit


def main() -> int:
    ap = argparse.ArgumentParser()
    nu = datetime.date.today()
    ap.add_argument("--van", default=str(nu.year))
    ap.add_argument("--tot", default=f"{nu.year}-{nu.month:02d}")
    ap.add_argument("--lijsten", default="", help="komma-gescheiden, bv. top60,fictie (leeg = alle actieve)")
    args = ap.parse_args()
    van, tot = periode(args.van, False), periode(args.tot, True)
    if van > tot:
        raise SystemExit("Het begin ligt na het einde.")
    lijsten = [x.strip() for x in args.lijsten.split(",") if x.strip()] or list(actieve_lijsten())
    onbekend = [x for x in lijsten if x not in CHARTS]
    if onbekend:
        raise SystemExit(f"Onbekende lijst(en): {', '.join(onbekend)}. Kies uit: {', '.join(CHARTS)}")

    done = {(h["week"], h["chart"]) for h in load_history()}
    books = load_books()
    buffer, totaal, op_rij = [], 0, 0

    def opslaan():
        nonlocal buffer, totaal
        if buffer:
            bewaar(buffer, books)
            totaal += len(buffer)
            buffer = []

    try:
        for chart in lijsten:
            todo = [w for w in weken(van, tot) if (w, chart) not in done]
            print(f"\n=== {CHARTS[chart]['naam']}: {van} tot {tot}, {len(todo)} weken op te halen ===")
            for week in todo:
                time.sleep(PAUZE)
                page = haal(url_voor(chart, week))
                if page is None:
                    op_rij += 1
                    print(f"  {week}: niet bereikbaar")
                    if op_rij >= MAX_MISLUKT_OP_RIJ:
                        print("\nDe site is tijdelijk niet bereikbaar. Wat al binnen is wordt bewaard;"
                              " start later opnieuw om de rest op te halen.")
                        raise StopIteration
                    continue
                op_rij = 0
                pweek = week_van_pagina(page)
                rows = parse_lijst(page)
                if pweek != week or len(rows) < 5:
                    print(f"  {week}: geen lijst (pagina toont {pweek or 'niets'}, {len(rows)} boeken)")
                    continue
                buffer.extend(verwerk_lijst(chart, week, rows, books))
                done.add((week, chart))
                print(f"  {week}: {len(rows)} boeken")
                if len(buffer) >= 3000:
                    opslaan()
            opslaan()
    except Geblokkeerd:
        print("\nDe site weigert de toegang (403). Wat al binnen is wordt bewaard.")
    except StopIteration:
        pass
    opslaan()
    write_totals(load_history())
    print(f"\nKlaar: {totaal} noteringen toegevoegd, totalen herberekend.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
