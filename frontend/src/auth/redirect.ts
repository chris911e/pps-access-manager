import type { RedirectRequest } from "../api";

/**
 * Reads which project sent the user here. /auth/authorize passes its parameters on to this page.
 *
 * Returns null if it was none. The backend decides whether the request is valid.
 */
export function readRedirectRequest(search: string): RedirectRequest | null {
  const params = new URLSearchParams(search);
  if (!params.has("client_id") && !params.has("redirect_uri")) return null;
  return {
    client_id: params.get("client_id") ?? "",
    redirect_uri: params.get("redirect_uri") ?? "",
    code_challenge: params.get("code_challenge") ?? "",
    state: params.get("state") ?? undefined,
  };
}
