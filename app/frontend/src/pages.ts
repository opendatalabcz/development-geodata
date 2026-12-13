import { useEffect, useState } from "react";

/** Pages of the app, in the order of the tabs in the header. A server that serves the built app must
 * answer these paths with index.html; the Vite dev server does so by itself. */
export const PAGES = [
  { id: "map", label: "Mapa", path: "/" },
  { id: "analysis", label: "Analýza oblasti", path: "/analyza" },
  { id: "changes", label: "Změny", path: "/zmeny" },
  { id: "about", label: "O aplikaci", path: "/o-aplikaci" },
] as const;

export type Page = (typeof PAGES)[number]["id"];

/** An area named in the address, e.g. ?oblast=obec-583251 (a municipality) or ?oblast=cast-411531 (a part). */
export interface AreaRef {
  kind: "municipality" | "district";
  code: number;
}

const AREA_PARAM = "oblast";
const AREA_WORDS = { municipality: "obec", district: "cast" } as const;

const pathOf = (page: Page) => PAGES.find((p) => p.id === page)!.path;

function pageOf(path: string): Page | undefined {
  return PAGES.find((p) => p.path === path.replace(/(.)\/$/, "$1"))?.id;
}

function areaOf(search: string): AreaRef | null {
  const match = new URLSearchParams(search).get(AREA_PARAM)?.match(/^(obec|cast)-(\d+)$/);
  if (!match) return null;
  return { kind: match[1] === "obec" ? "municipality" : "district", code: Number(match[2]) };
}

function searchOf(area: AreaRef | null): string {
  return area ? `?${AREA_PARAM}=${AREA_WORDS[area.kind]}-${area.code}` : "";
}

export const sameArea = (a: AreaRef | null, b: AreaRef | null) => a?.kind === b?.kind && a?.code === b?.code;

interface Address {
  page: Page;
  area: AreaRef | null;
}

function read(): Address {
  return { page: pageOf(window.location.pathname) ?? "map", area: areaOf(window.location.search) };
}

/** The page and the chosen area in the address. Every change is a new history entry, so the
 * browser's back and forward buttons move between pages and areas. */
export function useAddress() {
  const [address, setAddress] = useState<Address>(() => {
    const found = read();
    // an unknown address shows the map, and the address says so
    const canonical = pathOf(found.page) + searchOf(found.area);
    if (canonical !== window.location.pathname + window.location.search) history.replaceState(null, "", canonical);
    return found;
  });
  useEffect(() => {
    const update = () => setAddress(read());
    window.addEventListener("popstate", update);
    return () => window.removeEventListener("popstate", update);
  }, []);

  /** Changes the page, the area or both in one history entry; `replace` corrects the address
   * without a new entry, e.g. for an unknown area. */
  const navigate = (changes: Partial<Address>, replace = false) => {
    const next = { ...address, ...changes };
    if (next.page === address.page && sameArea(next.area, address.area)) return;
    const url = pathOf(next.page) + searchOf(next.area);
    if (replace) history.replaceState(null, "", url);
    else history.pushState(null, "", url);
    setAddress(next);
  };
  return { page: address.page, area: address.area, navigate };
}
