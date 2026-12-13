import { formatMonth, type DatasetRange } from "./timeline";

export default function AboutPage({ range }: { range: DatasetRange }) {
  const firstSnapshot = formatMonth(range.first_snapshot_month, range);
  const lastSnapshot = formatMonth(range.last_snapshot_month, range);

  return (
    <main className="page">
      <h2>O aplikaci</h2>
      <p>
        Aplikace vznikla jako projekt bakalářské práce. Ukazuje, jak se v čase měnily budovy v Brně a okolí: kdy
        vznikly, jak se měnily jejich údaje a kdy zanikly.
      </p>

      <h3>Data</h3>
      <ul>
        <li>
          Data pocházejí z registru RÚIAN, ze kterého jsou z měsíčních snímků sestavené verze každého stavebního
          objektu.
        </li>
        <li>
          Měsíční snímky registru jsou od {firstSnapshot} do {lastSnapshot}. Co se v registru změnilo během
          měsíce, platí na mapě pro celý měsíc.
        </li>
      </ul>
      <p className="note">
        Září 2015 je prvním snímkem registru. Pro období před tímto datem je mapa sestavená zpětně podle data
        dokončení budovy. Jedná se o hrubou rekonstrukci, časový posuvník proto zobrazuje aktualizace po letech a
        ne po měsících.
      </p>

      <h3>Zdroje a licence</h3>
      <ul>
        <li>
          Data: RÚIAN, © ČÚZK,{" "}
          <a href="https://creativecommons.org/licenses/by/4.0/deed.cs" target="_blank" rel="noopener">
            CC BY 4.0
          </a>
          . Data jsou upravená: z měsíčních snímků je sestavená historie verzí, vyčištěná a hranice území jsou
          zjednodušené pro zobrazení.
        </li>
        <li>
          Podkladová mapa:{" "}
          <a href="https://openfreemap.org" target="_blank" rel="noopener">
            OpenFreeMap
          </a>
          , ©{" "}
          <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">
            OpenMapTiles
          </a>
          , data ©{" "}
          <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
            přispěvatelé OpenStreetMap
          </a>
          .
        </li>
      </ul>
    </main>
  );
}
