"""Herkenning van een Bestseller 60-pagina (debestseller60.nl)."""
import html
import re


def _schoon(x: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip()


def lijstweek(page: str) -> str | None:
    """Week van de getoonde lijst als JJJJWW, uit de canonieke link of de weeklinks."""
    m = re.search(r'<link[^>]+rel="canonical"[^>]+href="https?://www\.debestseller60\.nl/(\d{6})', page)
    if not m:
        m = re.search(r'href="https?://www\.debestseller60\.nl/(\d{6})/fictie', page)
    return m.group(1) if m else None


def parse_lijst(page: str) -> list[dict]:
    rows, seen = [], set()
    kaarten = re.split(r'<div\s+class="card"[\s>]', page)[1:]
    for k in kaarten:
        pos = re.search(r'class="card__position[^"]*">\s*(\d+)\s*<', k)
        hist = re.search(r'debestseller60\.nl/history/(\d+)', k)
        titel = re.search(r'class="card__title[^"]*"[^>]*>(.*?)</div>', k, re.S)
        if not pos or not hist or not titel:
            continue
        bid = hist.group(1)
        if bid in seen:
            continue
        seen.add(bid)
        auteur = re.search(r'class="card__author">(.*?)</div>', k, re.S)
        tags = [_schoon(t) for t in re.findall(r'class="card__tags__tag">(.*?)</div>', k, re.S)]
        isbn = next((t.replace("ISBN", "").strip() for t in tags if t.startswith("ISBN")), "")
        prijs = next((t for t in tags if "€" in t), "")
        datum = next((t for t in tags if re.fullmatch(r"\d{2}-\d{2}-\d{4}", t)), "")
        uitgever = next((t for t in tags if t not in (isbn, prijs, datum) and not t.startswith("ISBN")), "")
        cover = re.search(r'class="card__cover__img"[^>]*src="([^"]+)"', k)
        hebban = re.search(r'data-url="(https://www\.hebban\.nl/[^"]+)"', k)
        samenvatting = re.search(r'class="card__summary">(.*?)</div>', k, re.S)
        if datum:
            d, m_, j = datum.split("-")
            datum = f"{j}-{m_}-{d}"
        rows.append({
            "rank": int(pos.group(1)),
            "id": bid,
            "title": _schoon(titel.group(1)),
            "author": _schoon(auteur.group(1)) if auteur else "",
            "publisher": uitgever,
            "isbn": isbn,
            "price": prijs,
            "released": datum,
            "cover": cover.group(1) if cover else "",
            "hebban": hebban.group(1) if hebban else "",
            "summary": _schoon(samenvatting.group(1)) if samenvatting else "",
        })
    rows.sort(key=lambda r: r["rank"])
    return rows
