import { useEffect, useState } from "preact/hooks";

import type { ApiError } from "../api";
import { goTo } from "../navigation";

/**
 * Loads data when `deps` change, and again when `reload` is called.
 * Keeps showing the old data meanwhile, and ignores answers that arrive too late.
 */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let outdated = false;
    load().then(
      (result) => {
        if (outdated) return;
        setData(result);
        setError(null);
      },
      (cause: ApiError) => {
        if (outdated) return;
        if (cause.status === 401)
          goTo("/login"); // the session has ended
        else setError(cause);
      },
    );
    return () => {
      outdated = true;
    };
  }, [...deps, version]);

  return { data, error, reload: () => setVersion((v) => v + 1) };
}
