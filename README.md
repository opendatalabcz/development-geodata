# Historie stavebních objektů z RÚIAN

Bakalářská práce – sestavení verzované historie stavebních objektů z měsíčních
snapshotů RÚIAN VFR (ČÚZK).

```
pip install -e .
python -m ruian_history.pipeline.build_region --municipality 539309
```

Data (history state, exports, cleaned exports) goes to `./data/`; set
`RUIAN_DATA_DIR` to use another directory.

Podrobnosti k pipelině (rozsah měsíců, navazování běhů, výstupy) jsou v
[src/ruian_history/pipeline/README.md](src/ruian_history/pipeline/README.md).

- `src/ruian_history/pipeline/` – vlastní pipeline (stažení, parsování, historie, exporty)
- `src/ruian_history/cleaning/` – čištění výstupu pipeliny ([README](src/ruian_history/cleaning/README.md)), včetně číselníků
- `analysis/` – analytická část práce (`analyticka_cast/`) a profiling zdrojových dat (`data_profiling/`)
- `ui_design/` – návrh aplikace: [uživatelské scénáře](ui_design/user_scenarios.md), drátěné modely (`wireframes/`) a prototyp mapy (`prototype/`)
- `research/` – poznámky ke zdrojům a datovým sadám

## Licence

Zdrojový kód je pod licencí [Apache 2.0](LICENSE). Ta se nevztahuje na data třetích stran.

**Data ČÚZK.** Zdroj: ČÚZK, 2026, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.cs)
([podmínky poskytování prostorových dat ČÚZK](https://cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx)).
Týká se to i ukázkových souborů VFR v `analysis/data_profiling/`, číselníků v
`src/ruian_history/cleaning/codelists/` a výstupů odvozených z dat RÚIAN. Pipeline data upravuje:
z měsíčních snapshotů sestavuje historii verzí, čistí je a pro zobrazení zjednodušuje hranice území.

**Mapový podklad aplikace.** Dlaždice poskytuje [OpenFreeMap](https://openfreemap.org), schéma a styl
vycházejí z [OpenMapTiles](https://openmaptiles.org/), data jsou z
[OpenStreetMap](https://www.openstreetmap.org/copyright) (© přispěvatelé OpenStreetMap, licence ODbL).
