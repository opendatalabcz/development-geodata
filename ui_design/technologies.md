# Technologie aplikace

Aplikace bude veřejně hostovaná. Začíná s okolím Brna a počítá s rozšířením na celé Česko.

| Část | Technologie | Proč |
|---|---|---|
| Databáze | PostgreSQL + PostGIS | prostorové indexy, mapové dlaždice (`ST_AsMVT`), šestiúhelníková mřížka, statistiky; pro vyhledávání `pg_trgm` a `unaccent` |
| Backend | Python + FastAPI | stejný jazyk jako pipeline, automatická dokumentace API; SciPy pro míry souvislosti |
| Mapové dlaždice | `ST_AsMVT` přes FastAPI, s cache | odpovídá [návrhu endpointů](endpoints.md), obsah dlaždic je plně pod kontrolou |
| Frontend | React + TypeScript + Vite | vhodné pro provázané panely, filtry a mapy |
| Mapa | MapLibre GL JS | vykreslení, filtrování a obarvení budov v prohlížeči; v režimu porovnání dvě synchronizované mapy |
| Grafy | Apache ECharts | sloupcové, skládané a spojnicové grafy, heatmapa, boxplot |
| Podkladová mapa | OpenFreeMap (světlý styl) | vektorový podklad, na kterém vyniknou barvy budov; ověřit podmínky použití |
| Nasazení | Docker Compose | stejné spuštění lokálně i na serveru |

Souřadnice: v databázi EPSG:5514 pro měření a EPSG:3857 pro dlaždice.

## Rozšíření na celé Česko

Je potřeba včas ověřit na větších datech:

- **Dlaždice při malém přiblížení** obsahují mnoho budov se všemi verzemi. Možnosti: méně atributů,
  agregace nebo předgenerované dlaždice (PMTiles).
- **Statistiky a počty** pro velké oblasti může být nutné předpočítat po každé měsíční aktualizaci.

## Zatím nerozhodnuto

- poskytovatel hostingu;
- letecké snímky z mapových služeb ČÚZK jako druhý podklad.
