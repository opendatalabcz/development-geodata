# Návrh databáze

Schéma je v [`app/db/schema.sql`]

## Tabulky

| Tabulka | Obsah |
|---|---|
| `building_version` | jedna řádka na verzi budovy, všechny atributy, platnost a geometrie |
| `building` | jedna řádka na budovu (`code`, obec) |
| `region`, `municipality`, `district` | kraje, obce a části obcí s názvy a hranicemi |
| `codelist_value` | názvy hodnot číselníků (využití, konstrukce, …) |
| `dataset_info` | první a poslední zpracovaný snapshot |

Zdrojem je `data/clean_output/*_history_clean.parquet`.

Názvy částí obcí (`district.name`) doplní import z číselníku ČÚZK
[`UI_CAST_OBCE.csv`](../src/ruian_history/cleaning/codelists/UI_CAST_OBCE.csv)
([zdroj](https://services.cuzk.cz/sestavy/cis/UI_CAST_OBCE.zip), staženo 2026-12-04; oddělovač `;`,
kódování `cp1250`).

Budovy bez čísla popisného či evidenčního (`building_type_code` 3) v RÚIAN kód části obce nemají.
Doplňuje ho [čištění dat](../src/ruian_history/cleaning/README.md#doplňování-district_code) a takové
řádky označuje `district_inferred`.

## Hranice

Zdrojem jsou shapefily RÚIAN od ČÚZK v EPSG:5514
([stát](https://services.cuzk.gov.cz/shp/stat/epsg-5514/),
[jednotlivé obce](https://services.cuzk.gov.cz/shp/obec/epsg-5514/)). Import je stáhne do `data/`,
do repozitáře se neukládají.

| Úroveň | Vrstva | Poznámka |
|---|---|---|
| kraj | `VUSC_P` | |
| obec | `OBCE_P` | `VUSC_KOD` přiřazuje obec ke kraji |
| část obce | `KATUZE_P` (katastrální území) | části obcí mají v RÚIAN jen definiční bod |

- Část obce dostane polygon katastrálního území, ve kterém leží většina jejích budov se zapsaným kódem
  (ne odhadnutým). Obec s jedinou částí použije hranici obce. Pokud vztah částí a katastrálních území
  není 1 : 1, hranice zůstane prázdná. V datech Brna a okolí 1 : 1 vychází u všech tří obcí s více
  částmi (Brno, Mokrá-Horákov, Šlapanice); jinde je to potřeba ověřit.
- Hranice se zjednoduší pro zobrazení, a to společně za celou úroveň (`shapely.coverage_simplify`), aby
  mezi sousedy nevznikly mezery a překryvy. Toleranci pro každou úroveň je potřeba vyzkoušet.
- Budovy se k oblastem přiřazují podle kódů, ne podle polygonů.
- Data jsou pod licencí CC BY 4.0
  ([podmínky ČÚZK](https://cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx));
  v aplikaci je nutné uvést zdroj „ČÚZK, [rok]“.

## Čas

Data v databázi zůstávají tak, jak jsou ve zdroji (`valid_from`, `valid_to`, `completion_date`). Pro mapu
a počty se pracuje po celých měsících: číslo měsíce je `rok * 12 + měsíc - 1` (leden = 0), takže
květen 2010 je 24124.

Každá verze má `start_month` a `end_month` (`end_month` je `NULL` u platné verze). Verze je v měsíci `m`
platná, když `start_month <= m` a (`end_month` je `NULL` nebo `m < end_month`).

- `start_month` plní import podle pravidla ze scénáře S1:
  - **první verze budovy**: měsíc z `min(completion_date, valid_from)` (jen její vlastní datum dokončení,
    ne datum z pozdějších verzí; dokumentace RÚIAN o zpětném přepisu opravených dat nic neříká), bez
    `completion_date` z `valid_from`;
  - **další verze**: měsíc z `valid_from`.
- `end_month` počítá databáze sama z `valid_to`.
- Co začne nebo skončí během měsíce, platí pro celý měsíc: budova dokončená 20. 5. je vidět už v květnu.
  Snapshoty s `valid_from` ve dnech 2–3 (2018-12-02, 2019-03-02, 2021-03-03, 2021-06-02) tak nepotřebují
  zvláštní úpravu.
- Posuvník před 2015-09 chodí po letech; rok znamená jeho prosinec.
- `start_unknown`: první verze budovy bez data dokončení. Při zapnuté volbě „Neznámý rok dokončení“
  se zobrazí i v měsících `m < start_month`, tedy dřív, než se budova objevila v registru (u budov
  z prvního snapshotu před 2015-09, u později zapsaných až do jejich zápisu).
- **zaniklá budova** (volba „Zaniklé budovy“): poslední verze s `end_reason = 'removed'` a
  `end_month <= m`.

Import musí zkontrolovat, že v jednom měsíci je nejvýše jeden snapshot a že `start_month` každé další
verze se rovná `end_month` té předchozí.

## Verze v historii budovy

Časová osa v detailu budovy (S4) ukazuje všechny verze, jeden řádek na verzi, bez slučování.

- **Zobrazené atributy** (14): typ, využití, konstrukce, podlaží, byty, zastavěná plocha, datum dokončení,
  přípojky vody, kanalizace a plynu, výtah, vytápění, čísla domů a parcely.
- **Nezobrazené**: obrys a bod budovy (vidět jsou na mapě), kód části obce, `iskn_building_id` a technické
  sloupce (`record_valid_from`, `change_proposal_global_id`, `transaction_id`).
- U každé verze se ukáže, které zobrazené atributy nebo jaká geometrie se oproti předchozí změnily.
  Verze, u které se nezměnilo nic z toho (jen ISKN id, kód části obce, nebo nic viditelného), má
  u řádku poznámku „beze změny zobrazených údajů“.
- Které údaje se změnily, ukládá import do `building_version.changed` (pole názvů atributů a `geometry`;
  `NULL` u první verze, prázdné, když se nic zobrazeného nezměnilo). Detail budovy i stránka Změny (S5)
  vycházejí z tohoto sloupce.

## Souřadnice

- `geom_3857` je to, co jde do dlaždic (polygon, jinak bod); převod z S-JTSK se dělá jednou při importu.
- `location_5514` je těžiště nebo definiční bod v metrech; slouží pro šestiúhelníkovou mřížku v S5, aby
  měly buňky stejnou skutečnou velikost.
- Původní polygon v S-JTSK se do databáze neukládá; je-li potřeba, načte se znovu z Parquetu.

## Indexy

- **GiST** (prostorové), jen pro řádky s geometrií:
  - `geom_3857` – budovy v mapové dlaždici,
  - `location_5514` – body v oblasti nebo v šestiúhelníkové mřížce.
- **Jedinečné**:
  - `(code)` jen pro otevřené verze (`valid_to IS NULL`) – budova má nejvýše jednu platnou verzi,
  - `(code, valid_from)` – žádné duplicitní verze; zároveň slouží pro historii budovy.
- **B-strom** pro počty „platné v měsíci“:
  - `(municipality_code, start_month, end_month)` – v obci,
  - `(district_code, start_month, end_month)` – v části obce.
