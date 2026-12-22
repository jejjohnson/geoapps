import { useEffect, useState } from "react";

/** Load something again whenever `key` changes, once it has been still for a moment (a drag).
 *
 * While it loads the old data stays, unless `subject`, what the data is about, changed too. */
export function useLoad<T>(
  load: (() => Promise<T>) | null,
  key: string,
  subject = "",
): { data: T | null; error: string | null } {
  const [loaded, setLoaded] = useState<{ subject: string; data: T } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!load) {
      setLoaded(null);
      setError(null);
      return;
    }
    let stale = false;
    const timer = setTimeout(() => {
      load().then(
        (d) => {
          if (stale) return;
          setLoaded({ subject, data: d });
          setError(null);
        },
        (e) => !stale && setError(String(e)),
      );
    }, 200);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return { data: loaded?.subject === subject ? loaded.data : null, error };
}
