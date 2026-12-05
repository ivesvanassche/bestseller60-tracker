# bestseller60-tracker

Houdt elke week de Bestseller 60 (debestseller60.nl) bij en telt een totaalscore op.
Plaats 1 krijgt 60 punten, plaats 60 krijgt 1 punt.

## Bestanden

- `bestseller60.py`: haalt de lijst van deze week op.
- `backfill.py`: haalt oude weken op uit het archief (vanaf 2003).
- `parse_bs60.py`: herkent de boeken op een pagina van debestseller60.nl.
- `index.html`: de website (GitHub Pages).
- `data/history.csv`: alle wekelijkse noteringen.
- `data/totals.csv`: totaalstand per boek.
- `data/books.json`: per boek titel, auteur, uitgever, ISBN, prijs, verschijningsdatum, omslag en Hebban-link.
- `data/site.json`: compacte versie voor de website.

## Lijsten

Standaard alleen de Bestseller 60. De genrelijsten (fictie, non-fictie, spanning, jeugd,
culinair) zet je aan met `"actief": True` bovenaan `bestseller60.py`.

## Workflows (tab Actions)

- **Bestseller 60 wekelijks**: draait vanzelf op donderdag en zaterdag (de tweede keer is een vangnet).
- **Bestseller 60 historische data ophalen**: handmatig, met begin en einde als jaar (`2015`)
  of jaar-maand (`2015-03`). Weken die er al zijn, worden overgeslagen.

## Website

Per boek kun je aanduiden: gelezen, wil ik lezen, favoriet, op wishlist. Dat wordt in je browser bewaard;
met "Back-up downloaden" zet je het over naar een ander toestel. Met "Vinkjes delen" en een GitHub-sleutel
(fine-grained, alleen "Contents: Read and write" op deze repo) staan ze in `mijn/vinkjes.json` en ziet elk toestel dezelfde vinkjes.

### Wishlist

Met "Op wishlist" zet je een boek op je wishlist (los van "Wil ik lezen": bijvoorbeeld boeken die je wilt kopen of krijgen).
Het tabblad "Wishlist" toont al die boeken, nieuwste eerst, met de geschatte totaalprijs. Met "Kopieer wishlist"
of "Download als tekst" krijg je de lijst met titel, auteur, ISBN en prijs, klaar om door te sturen.
Het zoekadres van de bib-knop staat bovenaan het script in `index.html` (`BIB_URL`).
