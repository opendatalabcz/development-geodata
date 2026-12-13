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

const pathOf = (page: Page) => PAGES.find((p) => p.id === page)!.path;

function pageOf(path: string): Page | undefined {
  return PAGES.find((p) => p.path === path.replace(/(.)\/$/, "$1"))?.id;
}

/** The page in the address; the browser's back and forward buttons move between pages. */
export function usePage(): [Page, (page: Page) => void] {
  const [page, setPage] = useState<Page>(() => {
    const found = pageOf(window.location.pathname);
    // an unknown address shows the map, and the address says so
    if (!found) history.replaceState(null, "", "/");
    return found ?? "map";
  });
  useEffect(() => {
    const update = () => setPage(pageOf(window.location.pathname) ?? "map");
    window.addEventListener("popstate", update);
    return () => window.removeEventListener("popstate", update);
  }, []);
  const go = (target: Page) => {
    if (target === page) return;
    history.pushState(null, "", pathOf(target));
    setPage(target);
  };
  return [page, go];
}
