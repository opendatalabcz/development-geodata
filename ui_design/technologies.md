# Technologie aplikace


| Část | Technologie | Proč |
|---|---|---|
| Databáze | PostgreSQL + PostGIS | prostorové indexy, mapové dlaždice (`ST_AsMVT`), šestiúhelníková mřížka, statistiky |
| Backend | Python + FastAPI | stejný jazyk jako pipeline, automatická dokumentace API; SciPy pro míry souvislosti |
| Mapové dlaždice | `ST_AsMVT` přes FastAPI, s cache | obsah dlaždic je plně pod kontrolou |
| Frontend | React + TypeScript + Vite | vhodné pro provázané panely, filtry a mapy |
| Mapa | MapLibre GL JS | vykreslení, filtrování a obarvení budov v prohlížeči; v režimu porovnání dvě synchronizované mapy |
| Grafy | Apache ECharts | sloupcové, skládané a spojnicové grafy, heatmapa, boxplot |
| Nasazení | Docker Compose | stejné spuštění lokálně i na serveru |


