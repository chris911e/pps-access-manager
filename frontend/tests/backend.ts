import { vi } from "vitest";

import type { User } from "../src/api";

type Answer = { status?: number; body?: unknown };
type Handler = (body: any, url: URL) => Answer;

/**
 * Replaces fetch with a fake backend. Routes look like "GET /users/me".
 * Returns the requests made, so that tests can check them.
 */
export function fakeBackend(routes: Record<string, Handler | Answer>) {
  const requests: { route: string; body: any; query: string; headers: any }[] = [];
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    const url = new URL(path, "http://localhost");
    const route = `${init.method} ${url.pathname}`;
    const body = init.body ? JSON.parse(init.body as string) : undefined;
    requests.push({ route, body, query: url.search, headers: init.headers });
    const answer = routes[route];
    if (!answer) throw new Error(`Unexpected request: ${route}`);
    const { status = 200, body: data } = typeof answer === "function" ? answer(body, url) : answer;
    return new Response(status === 204 ? null : JSON.stringify(data), { status });
  });
  return requests;
}

export const NOT_LOGGED_IN = { status: 401, body: { detail: "Not logged in" } };

export const makeUser = (changes: Partial<User> = {}): User => ({
  id: changes.username ?? "alice",
  username: "alice",
  email: "alice@example.com",
  role: "user",
  is_active: true,
  created_at: "2026-12-24T12:00:00Z",
  ...changes,
});

export const ADMIN = makeUser({ username: "admin", email: "admin@example.com", role: "admin" });
