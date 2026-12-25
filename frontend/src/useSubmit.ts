import { useState } from "preact/hooks";

import { ApiError } from "./api";

/** Runs a form's action once at a time and keeps its error for display. */
export function useSubmit(action: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function onSubmit(event: Event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (cause) {
      setError(cause instanceof ApiError ? cause : new ApiError(0, "Something went wrong."));
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, onSubmit };
}
