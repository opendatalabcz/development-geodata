# Návrh endpointů API

## Společné

### `GET /api/meta`

Vrátí rozsah dat pro časový posuvník.

### `GET /api/attributes`

Vrátí seznam atributů s českými popisky, hodnotami číselníků a pevnými intervaly.

### `GET /api/areas`

Vrátí seznam obcí a jejich částí s jejich rozsahem v mapě.

### `GET /api/search?q={text}`

Vrátí oblasti (obce a jejich části) a budovy podle čísla domu nebo kódu odpovídající hledanému
textu; diakritika ani velikost písmen nerozhodují. Oblast má rozsah svých budov pro přiblížení mapy.

## Mapa (S1, S2)

### `GET /api/tiles/{z}/{x}/{y}.mvt`

Vrátí mapovou dlaždici s geometrií budov, atributy a platností jejich verzí.

### `GET /api/map/counts`

Vrátí počty budov k vybranému datu v oblasti i ve výřezu, rozdělené pro legendu: podle tříd obarvení
a s filtry (parametr `filters`) i podle toho, zda budova filtrům odpovídá, nelze to určit, nebo neodpovídá. S parametrem `area` (např. `municipality:583251`) se počítá jen ve vybrané oblasti.

### `GET /api/map/classes?attribute={attribute}`

Vrátí třídy pro obarvení mapy: pevné intervaly číselného atributu (stejné ve všech datech) nebo nejčastější kategorie.

### `GET /api/filters/options?attribute={attribute}&month={month}`

Vrátí hodnoty, které filtr atributu nabízí, s počty budov k datu;
u číselného atributu jeho rozsah.

## Detail budovy (S4)

### `GET /api/buildings/{code}`

Vrátí vše pro detail budovy: všechny verze, jejich atributy, změny mezi nimi, geometrii a případný zánik.

## Analýza oblasti (S3)

### `GET /api/stats/summary?month={month}&area={kind}:{code}`

Vrátí hodnoty pro souhrnné karty k danému měsíci a pro stejný měsíc o rok dříve. Bez `area` je to
celá datová sada.

### `GET /api/stats/distributions?month={month}&area={kind}:{code}`

Vrátí rozdělení všech atributů ve třídách, podle kterých se obarvuje mapa, a počet budov bez hodnoty.

### `GET /api/stats/construction`

Vrátí data pro grafy výstavby v čase.

### `GET /api/stats/relation?month={month}&area={kind}:{code}&x={attribute}&y={attribute}`

Vrátí počty budov v kombinacích tříd dvou atributů (třídy jako při obarvení mapy, bez „nezjištěno“,
nevyplněných a prázdných tříd) a míru jejich souvislosti: Cramérovo V, korelační poměr η nebo
Spearmanův ρ podle typů atributů; při méně než 30 budovách `null`.

### Úplnost dat

Vlastní endpoint nemá: podíl vyplněných, nezjištěných a nevyplněných hodnot každého atributu se
počítá z tříd a `missing` v `/api/stats/distributions`.

## Změny (S5)

Změny se datují podle snapshotů registru, ne podle dokončení: nová stavba v měsíci, kdy se poprvé objeví
v registru, zaniklá v měsíci prvního snapshotu bez ní, změněná v měsíci verze, ve které se změnil
některý zobrazený údaj nebo geometrie (sloupec `changed`, viz [`database.md`](database.md#verze-v-historii-budovy)).

Mapa změn vlastní endpoint nemá: dlaždice (`/api/tiles`) mají u každé verze `registered` (měsíc,
kdy se budova objevila v registru) a `last_change` (měsíc poslední změny zobrazených údajů nebo
geometrie do této verze) a třídu podle zvoleného období určí prohlížeč.

### `GET /api/changes/list?start={month}&end={month}&area={kind}:{code}&classes={classes}&offset={n}`

Vrátí počty řádků seznamu v každé třídě mapy (`new`, `removed`, `changed`) v měsících `start` až `end`
(včetně), počet budov, které mapa ukazuje jako změněné (`changed`), a jednu stránku (100) řádků tříd
`classes` od nejnovějšího. `classes` je čárkami oddělený seznam, bez něj se vypíšou všechny.
Nová a zaniklá budova má jeden řádek; změněná má řádek za každý údaj, ve kterém jednu hodnotu
nahradila jiná (i z „Nezjištěno“), a za změnu geometrie. Stejně jako na mapě není budova nová nebo
zaniklá v období zároveň změněná a doplnění chybějící hodnoty (nebo její smazání) budovu změní, ale
nevypíše se. Období se zkrátí na měsíce od prvního snapshotu + 1 do posledního.

### `GET /api/changes/timeline?area={kind}:{code}`

Vrátí počty nových, zaniklých a změněných staveb po měsících od měsíce po prvním snapshotu.

### `GET /api/changes/hotspots?from={date}&to={date}`

Vrátí šestiúhelníkovou mřížku s počty nových staveb a seznam největších ohnisek.
