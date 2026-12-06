import { useEffect, useState } from "react";

export interface Loaded<T> {
  url: string;
  data: T;
}

/** Loads JSON whenever `url` changes; null loads nothing. The previous result stays until the new
 * one arrives, so the caller can compare its `url`. */
export function useJson<T>(url: string | null): { loaded: Loaded<T> | null; failed: boolean } {
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null);
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  useEffect(() => {
    if (url === null) return;
    const request = new AbortController();
    fetch(url, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<T>;
      })
      .then((data) => {
        setLoaded({ url, data });
        setFailedUrl(null);
      })
      .catch(() => {
        if (!request.signal.aborted) setFailedUrl(url);
      });
    return () => request.abort();
  }, [url]);

  return { loaded, failed: url !== null && failedUrl === url };
}
