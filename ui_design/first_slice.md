# První řez aplikací

Cíl: nejmenší část aplikace, která prochází celým návrhem od Parquetu po mapu, aby se co nejdřív
ověřily největší technická rizika. Není to hotová funkce a nemusí být hezká.

**Hotovo**, když se v prohlížeči dá posunout posuvníkem čas nad mapou budov v oblasti Brna a znají se
změřené hodnoty z části „Co se měří“.

## Rozsah

Je v něm: databáze, import, dlaždice, mapa s posuvníkem (S1 bez porovnání dvou map a bez zaniklých a
neznámých budov). Obarvení podle jednoho atributu (základ S2) až na konec, pokud zbude čas.

Není v něm: filtry, grafy, vyhledávání, detail budovy, změny, sdílení, přihlašování.

## Kroky

| # | Krok | Hotovo, když |
|---|---|---|
| 1 | `docker-compose.yml` s PostGIS, `app/db/schema.sql` se spustí při prvním startu | `docker compose up` vytvoří prázdné tabulky; schéma je opravené podle chyb |
| 2 | Import `data/clean_output/*_history_clean.parquet` do databáze (skript v Pythonu, `COPY`) | počty řádků odpovídají Parquetu (278 171 verzí, 124 567 budov); kontroly z [`database.md`](database.md) projdou přímo v SQL |
| 3 | Kontrolní dotaz „kolik budov platí v měsíci `m`“ a porovnání s prototypem pro Kuřim | stejné počty jako `prototype_data.py` k poslednímu dni několika měsíců; případné rozdíly jde vysvětlit pravidlem pro začátek první verze |
| 4 | Endpoint `/api/tiles/{z}/{x}/{y}.mvt` ve FastAPI | dlaždice se otevře v MapLibre; obsahuje `start_month`, `end_month` a atributy |
| 5 | Frontend: Vite + React + TypeScript, MapLibre s podkladem, vrstva budov, posuvník měsíců | posuvník mění filtr v prohlížeči bez nového načtení dlaždic |
| 6 | Měření (viz níže) a zápis výsledků | výsledky jsou v tabulce, rozhodnutí o dlaždicích je zapsané |

Kroky 1–3 jdou bez frontendu a ověří datový model nejdřív; krok 4 poprvé ověří, jestli dlaždice
s každou verzí stačí.

## Co se měří

1. **Velikost a rychlost dlaždic** při několika přiblíženích (středem Brna, okrajem, obcí). Pro každou:
   počet budov, velikost v KB (gzip), čas generování s cache a bez ní.
2. **Plynulost posuvníku**: kolik času zabere změna filtru pro celé město, zda nepřeskakuje při
   přehrávání.
3. **Doba dotazu** „platné v měsíci“ v obci i v celém Brně (počty pro legendu).
4. **Velikost databáze** a doba importu, abyste uměli odhadnout, kolik zabere celé Česko
   (Brno a okolí je 2,43 % ČR).

Pokud dlaždice s plnou historií nestačí (typicky při malém přiblížení): méně atributů, agregace nebo
předgenerované dlaždice (PMTiles). To patří do rozhodnutí v kroku 6.

## Co zjistit před nebo při řezu

- Ze scénářů vyplývá spousta pravidel, která jsou dvakrát: v SQL i v prohlížeči. Sepsat několik
  měsíců s očekávanými počty (krok 3) a použít je v testech obou stran.
- Podmínky použití podkladu OpenFreeMap a požadavky na uvedení zdroje dat ČÚZK.
- Zda se Docker Desktop spouští (při tvorbě tohoto návrhu neběžel, takže schéma ještě nebylo vyzkoušeno).

## Struktura repozitáře

```
app/
  db/schema.sql
  backend/    FastAPI, import dat
  frontend/   Vite + React + TypeScript
docker-compose.yml
```
