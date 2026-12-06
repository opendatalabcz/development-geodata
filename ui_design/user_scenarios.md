# Uživatelské scénáře aplikace



U každého scénáře je návrh obrazovky ([wireframes/](wireframes/)). 

Mapy a hodnoty vycházejí z dat obce Kuřim
(skript [`make_wireframes.py`](prototype/make_wireframes.py)); ovládací prvky, text upozornění a odkaz
pro sdílení jsou jen ukázky. Interaktivní mapa je v notebooku
[`map_prototype.ipynb`](prototype/map_prototype.ipynb).

## Persony

| Persona | Typická otázka |
|---|---|
| Urbanista / úředník obce | Kde a jak rychle město roste? Jaké budovy se staví? |
| Analytik realit / developer | Které oblasti se zastavují a jakým typem zástavby (byty × domy)? |
| Výzkumník / student | Jak spolu atributy souvisejí; jak spolehlivý je registr? |
| Občan / místní historik | Co se dělo s *touto* budovou / ulicí v čase? |

## Základní scénáře

### S1 — Mapa s časovým posuvníkem 
*„Zobrazit budovy, jak vypadaly v březnu 2019, možnost procházet časem.“*

- Mapa budov (polygon, pokud existuje, jinak definiční bod) zobrazených k vybranému datu `t`
  (porovnává se po celých měsících, viz [`database.md`](database.md#čas)):
  `začátek <= t < valid_to` (nebo `valid_to` null).
  - **první verze objektu**: `začátek = min(completion_date, valid_from)`; pokud `completion_date`
    chybí, `začátek = valid_from`. 
  - **další verze**: `začátek = valid_from`. Zpětně se prodlužuje jen první verze,
    jinak by se verze téhož objektu překrývaly.
- Posuvník od nejstaršího data dokončení po 2026-08: před 2015-09 krok po letech, od 2015-09
  po měsících (snapshoty), aby staletí bez snapshotů nezabrala většinu osy; tlačítko
  přehrát/pozastavit.
- **Výběr data**: kdo nechce posouvat posuvník, klikne na zobrazené datum a zadá nebo vybere konkrétní
  měsíc (před 2015-09 jen rok); posuvník se na něj přesune.
- Režim **„Porovnat oblast v čase“**: rozdělená obrazovka se dvěma mapami stejné oblasti nebo budovy.
  Posun a přiblížení map jsou svázané, každá strana má vlastní časový posuvník a výběr data.
  Obarvení, filtry a volby zobrazení platí pro obě mapy; postranní panel ukazuje počty platných budov
  k oběma datům (v oblasti i ve výřezu) a kolik budov je jen v jednom z nich.
- **Vyhledávání** je v horní liště a ukazuje, co je vyhledáno.
- **Přiblížení kliknutím na oblast**: při malém přiblížení mapa ukazuje hranice krajů. Klik na kraj mapu
  přiblíží a ukáže jeho obce, klik na obec ji přiblíží a ukáže budovy; u obce s více částmi lze stejně
  přiblížit i část obce. Oblasti, pro které aplikace nemá data o budovách, jsou zašedlé a nelze na ně
  kliknout.
- **Postranní panel vpravo**: informace o tom, co je zobrazeno (např. „obec
  Kuřim“, počet platných budov v obci a z toho ve výřezu mapy, k jakému datu), obarvení a filtry (S2),
  volby zobrazení v mapě a legenda.
- Dvě volby zobrazení v mapě:
  - **Zaniklé budovy** – zapnuto: budovy zaniklé k datu `t` jsou světle červené, v poslední známé podobě,
    a lze na ně kliknout (detail S4). Vypnuto (výchozí): budova po zániku z mapy zmizí. Zaniklé budovy
    se nezapočítávají do počtů a grafů platných budov. 
  - **Neznámý rok dokončení** – zapnuto: budovy bez `completion_date` jsou světle šedé. Platné budovy
    jsou v mapě i při vypnuté volbě, jen bez odlišení. Zapnutá volba navíc ukáže budovy bez `completion_date`
    i v době před jejich prvním záznamem v registru: ty z prvního snapshotu před 2015-09, později
    zapsané až do jejich zápisu. U žádné z nich není známo, jestli v té době stála, takže některé mohou
    být ve skutečnosti novější. Takto doplněné budovy se od 2015-09 nezapočítávají do počtů a grafů
    platných budov, protože je registr v té době neevidoval.
- Období před 2015-09 je **rekonstrukce**, ne záznam registru, znázorněno v  rozhraní 
  (např. odlišené pozadí posuvníku a poznámka u mapy):
  - atributy (využití, podlaží, …) se přebírají z první známé verze; dřívější podoba budovy není známa,
  - chybí budovy zaniklé před 2015-09, takže mapa ukazuje jen dnes nebo nedávno evidované budovy,
    ne tehdejší město,
  - u budov bez `completion_date` není známo, kdy vznikly (viz volba „Neznámý rok dokončení“),
  - u starých budov bývá datum dokončení jen přibližné (zaokrouhlené na 31. 12.).


![Drátěný model S1](wireframes/s1_mapa_posuvnik.svg)

![Drátěný model S1 – porovnat oblast v čase](wireframes/s1_porovnani_v_case.svg)

### S2 — Obarvení a filtrování budov podle atributů 
*„Obarvení budov podle počtu podlaží.“ / „Zobrazení jen administrativních budov.“*

Pro obarvení i filtrování lze vybrat kterýkoli atribut budovy.

**Rozložení** je stejné jako v S1: mapa s posuvníkem a pravý postranní panel s informací
o zobrazené oblasti; vyhledávání je v horní liště. 

Dvě záložky, **Obarvení** a **Filtry**. V každé jsou nahoře ovládací prvky a pod nimi legenda s počty v obci a ve výřezu.
Pokud se obsah panelu nevejde na obrazovku, panel se posouvá.

**Obarvení**
- Výběr atributu pro barevnou vrstvu:
  - číselné (`floor_count`, `built_up_area`, `unit_count`, rok dokončení) →
    sekvenční třídy, rozdělení je přepínatelné; vysvětlení obou možností se zobrazí
    po najetí myší na tlačítko:
    - **pevné intervaly** (výchozí): meze předem dané pro daný atribut, stejné ve všech datech,
      takže barvy jsou porovnatelné v čase; šířka tříd nemusí být stejná a horní třída je otevřená
      (např. 10+ podlaží);
    - **kvantily**: meze podle zobrazených dat, aby v každé třídě byl podobný počet budov
      (u celočíselných atributů s mnoha stejnými hodnotami, např. podlaží, jen přibližně);
  - kategoriální (`usage_type_code`, `construction_type_code`, `building_type_code`,
    `elevator_code`, `heating_type_code`, přípojky) → odlišné barvy, top N + „ostatní“.
- Chybějící hodnoty mají vždy vlastní neutrální třídu („nevyplněno“) 
- U výběru atributu i v legendě je vidět, u kolika zobrazených budov je atribut známý
  („počet podlaží známý u N z M budov, X %“); legenda ukazuje počty ve všech třídách.
  Filtrem na třídu „nevyplněno“ lze zobrazit jen budovy s chybějící hodnotou.

**Filtrování a zvýraznění**
- Panel filtrů: výběr více hodnot pro kategoriální atributy, rozsahové posuvníky pro číselné,
  rozsah roku dokončení, obec / část města.
- Legenda barevné vrstvy zároveň slouží jako filtr (klik na třídu ji skryje/zobrazí).
Má tři třídy: **odpovídá filtrům** (modře),
  **nelze určit** (žlutě: některá filtrovaná hodnota chybí a známé hodnoty filtrům neodporují)
  a **neodpovídá** (světle šedě).
- Ostatní budovy lze **skrýt**, nebo **ponechat šedě**.

- Filtrovat lze podle jiného atributu, než podle kterého se barví („administrativní budovy obarvené podle podlaží“):
  aktivní filtry platí i po přepnutí na záložku Obarvení (záložka Filtry ukazuje jejich počet). Barvy pak
  dostanou jen odpovídající budovy.

- Barvy i filtry se přepočítají s posuvníkem času.
- Volba „Neznámý rok dokončení“ (S1) je dostupná jen bez obarvení a filtrů, protože v nich má šedá
  jiný význam.
- Pokryje i otázky na infrastrukturu, např. mapu budov *bez* přípojky kanalizace
  (potenciální mezery v infrastruktuře).

![Drátěný model S2 – obarvení](wireframes/s2_obarveni.svg)

![Drátěný model S2 – filtry](wireframes/s2_filtry.svg)

**Kombinace: obarvení a filtry zároveň**
- Rozložení a záložky se nemění. Obrázek ukazuje záložku Obarvení s jedním aktivním filtrem
  (záložka Filtry ukazuje jejich počet).
- Mapa rozlišuje dvě informace zvlášť: **tmavý obrys** znamená „odpovídá filtrům“, **výplň** je
  hodnota barevného atributu.
- Legenda je rozdělená na dvě části s počty v obci a ve výřezu:
  - **odpovídá filtrům** (celkem a po třídách barevného atributu, včetně bílé třídy s obrysem
    „nevyplněno“),
  - **ostatní**: **nelze určit** (žlutě) a **neodpovídá filtrům** (světle šedě).
- Počet budov se známým barevným atributem se vztahuje k budovám odpovídajícím filtrům.


![Drátěný model S2 – obarvení a filtry dohromady](wireframes/s2_kombinace.svg)

### S3 — Analýza vybrané oblasti: souhrn, grafy, porovnání a vztahy 
*„Jak vypadá rozdělení typů budov v této části města? Jak rychle se zastavuje?“*

**Rozložení**: jedna dlouhá, posuvná stránka. Nahoře výběr oblasti a souhrnné karty, pod nimi grafy
pod sebou, každý na celou šířku. Vpravo je **obsah** s odkazy na jednotlivé grafy, který při
posouvání zůstává na místě.

1. **Rozdělení atributů** – jeden graf pro každý atribut.
2. **Výstavba v čase** – vývoj typů využití, konstrukce podle období dokončení, tempo výstavby.
3. **Vztahy mezi atributy** – jeden graf pro dvojici atributů.
4. **Úplnost dat** – podíl známých hodnot pro každý atribut.

**Výběr**
- Celá obec nebo její část (`district_code`) – klikem v mapě nebo ze seznamu; případně celá datová sada.


**Souhrnné karty**
- počet budov, průměrná zastavěná plocha, medián podlaží, bytů celkem a nové / zaniklé za posledních
  12 měsíců (například „+ 21 / − 8“, pod tím čistý přírůstek);
- změna oproti loňsku jako malé ▲▼ rozdíly na kartách;
- pokud hodnota nevychází ze všech budov, karta to uvádí („vyplněno v 795 z 3 573“).

**Grafy atributů**
- U každého grafu je uvedena vyplněnost: kolik budov do něj vstupuje a kolik jich chybí kvůli
  nevyplněné hodnotě.
- Procenta v grafech doplňuje počet budov, například „35 % (1 228)“.
- kategoriální → sloupcový graf s nejčastějšími hodnotami a třídou „ostatní“;
  druh konstrukce je sloučený do skupin materiálů (zdivo, stěnové panely, dřevo, monolit, jiné);
- číselný → rozdělení do tříd (počet podlaží, počet bytů, zastavěná plocha, rok dokončení).
- Propojení graf ↔ mapa: klik na sloupec vyfiltruje/zvýrazní dané budovy na mapě.

**Porovnání**
- Každý graf atributu má vlastní volbu **„Porovnat s“** (jiná oblast nebo celá datová sada).
  Porovnání se zobrazí přímo v grafu: u každé hodnoty dva sloupce a vpravo na dvou řádcích procenta
  s počty. Pod grafem je na dvou řádcích vyplněnost obou oblastí, protože se může výrazně lišit.


**Grafy výstavby v čase** 
- **Vývoj v čase – typy využití**: počet dokončených budov za rok, skládané sloupce podle využití
  (rodinný dům, bytový dům, garáž, ostatní).
- **Druh konstrukce podle období dokončení**: 100% skládané sloupce, u každého období počet budov.
- **Tempo výstavby podle roku dokončení**: spojnicový graf všech dokončených budov za rok.
- Všechny tři vycházejí z budov platných k vybranému datu, takže dříve zaniklé v nich nejsou.



#### Vztahy mezi atributy
*„Mají vyšší budovy výtah? Která konstrukce se pojí s jakým využitím?“*

Navazuje na analytickou část. Uživatel vybere dva atributy (X, Y) a aplikace
zvolí graf. Typ grafu se nepřepíná ručně:

| X | Y | Graf | Příklad otázky |
|---|---|---|---|
| kategoriální | kategoriální | heatmapa (procenta + počty) | druh konstrukce × způsob využití |
| číselný | kategoriální | boxplot / violin podle kategorie | počet podlaží podle využití |
| kategoriální (téměř binární) | číselný | seskupené sloupce podílu | přítomnost výtahu podle počtu podlaží (1, 2, …, 10+) |
| číselný | číselný | 2D hustota (hexbin) | zastavěná plocha × počet podlaží |


- Zobrazit velikost vzorku a podíl chybějících hodnot pro dvojici (počítají se jen řádky s oběma hodnotami).
- ? míra asociace vedle grafu s popiskem.
  Míra závisí na typech atributů a u grafu je uveden její název:
  - kategorie × kategorie: Cramérovo V;
  - číslo × číslo: Spearmanův koeficient ;
  - číslo × kategorie: korelační poměr η.
- Hodnoty různých měr nejsou navzájem porovnatelné. Při malém počtu budov se míra nezobrazí nebo
  je u ní upozornění.

![Drátěný model S3](wireframes/s3_analyza_oblasti.svg)

### S4 — Vyhledání budovy, detail a historie 
*„Co se s touto budovou dělo?“*

- Vyhledávací pole využívající `house_numbers`, obec, část obce, `code`; výsledek otevře
  detail budovy. 
- Klik na budovu → boční panel:
  - atributy **vybrané verze** (typ, využití, konstrukce, podlaží, byty, plocha, datum dokončení, vybavení, čísla domů, parcely);
    nevyplněné se neskrývají, ale jsou označené „nevyplněno“, a je vidět, kolik atributů je známých;
  - **časová osa verzí**: jeden řádek na verzi s `valid_from`–`valid_to` a informací, které atributy se změnily.
    Ukazují se všechny verze; ta, u které se nezměnil žádný zobrazený atribut ani geometrie, má
    poznámku „beze změny zobrazených údajů“ ([`database.md`](database.md#verze-v-historii-budovy));
- Klik na jiný řádek vybere danou verzi: atributy ukážou její hodnoty a posuvník mapy se přesune na její začátek.

![Drátěný model S4](wireframes/s4_detail_budovy.svg)



### S5 — Co a kde se měnilo 
*„Co se tu za poslední dobu změnilo a kde se nejvíc staví?“*

Různé pohledy na změny mezi dvěma daty ve vybrané oblasti. Změny v registru dávají smysl
jen od 2015-09.

Pohledy **Rozdíl v mapě** a **Ohniska růstu** se přepínají nad mapou. Vedle
přepínače je výběr období (**od – do**); vyhledaná oblast je v horní liště.

U každého pohledu je uvedeno, z kolika budov a změn vychází; u pohledů na konkrétní atribut
i počet budov, kde není známý.

- **Rozdíl v mapě**: stavby ve zvoleném období (z `end_reason` a začátků verzí) ve třech třídách:
  **nové v registru**, **zaniklé stavby** a **změněné stavby**.
- **Seznam změn**: nové, zaniklé, změněné využití/podlaží, řazené podle data; klik → přiblížení
  na budovu a její detail (S4). K tomu souhrn (N nových, N zaniklých, N překlasifikovaných).
  Užitečné pro plánovače a novináře.
- **Časová osa pod mapou**: nové a zaniklé stavby po měsících s vyznačeným zvoleným obdobím; výběr
  tažením = nastavení období. Zviditelní hromadné aktualizace a díru 2016-05, aby uživatele
  nepřekvapily.
- **Ohniska růstu**: hexagonální mřížka s počtem staveb nových v registru za zvolené období, seznam
  největších ohnisek (počet a nejčastější využití; klik přiblíží mapu) a animace, která období
  posouvá po letech. Třídy legendy jsou pevné, aby byly snímky porovnatelné.
- **Nejčastější změny využití**: malý panel v pohledu Rozdíl v mapě s nejčastějšími dvojicemi
  původní → nové využití, jejich počty a celkovým počtem změn využití v období. Samostatný pohled
  nemá.

![Drátěný model S5 – rozdíl v mapě](wireframes/s5_zmeny.svg)

![Drátěný model S5 – ohniska růstu](wireframes/s5_ohniska.svg)

### S6 — Sdílení a export 
*„Chci exportovat mapu/graf jako obrázek. / Chci tento pohled sdílet jako odkaz.“*


