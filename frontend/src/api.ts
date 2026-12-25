/** Typed client for the backend. The field names match backend/src/pps_access_manager/schemas.py. */

export type Role = "admin" | "user";

export interface User {
  id: string;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface UserPage {
  items: User[];
  next_cursor: string | null;
  /** Only on the first page. */
  total: number | null;
}

export interface UserFilters {
  search?: string;
  role?: string;
  is_active?: string;
}

export interface NewUser {
  username: string;
  email: string;
  password: string;
  role: Role;
}

export type UserChanges = Partial<NewUser & { is_active: boolean }>;

export interface RegistrationKey {
  id: number;
  note: string | null;
  created_at: string;
  expires_at: string;
}

export interface KeyChanges {
  note?: string | null;
  expires_in_days?: number;
}

export interface NewProject {
  name: string;
  redirect_uri: string;
}

export interface Project extends NewProject {
  /** The client ID that the project uses. */
  id: string;
  created_at: string;
}

export interface RedirectRequest {
  client_id: string;
  redirect_uri: string;
  code_challenge: string;
  state?: string;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    /** Messages for single form fields, by field name. */
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

interface ValidationIssue {
  loc: (string | number)[];
  msg: string;
}

async function toError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null);
  const detail: string | ValidationIssue[] | undefined = body?.detail;
  if (Array.isArray(detail)) {
    const fields = Object.fromEntries(
      detail.map(({ loc, msg }) => [loc.at(-1), msg.replace(/^String should/, "Should")]),
    );
    return new ApiError(response.status, "Please check your input.", fields);
  }
  return new ApiError(response.status, detail ?? "Something went wrong. Please try again.");
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  // The backend accepts the session cookie only together with this header (CSRF protection).
  const headers: Record<string, string> = { "X-Requested-With": "pps-frontend" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(path, { method, headers, body: JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Can't reach the server. Please try again.");
  }
  if (!response.ok) throw await toError(response);
  return response.status === 204 ? (undefined as T) : response.json();
}

function query(params: object): string {
  const given = Object.entries(params).filter(([, value]) => value !== undefined && value !== "");
  return given.length ? `?${new URLSearchParams(given)}` : "";
}

export const api = {
  /** The logged-in user, or null. */
  me: () =>
    request<User>("GET", "/users/me").catch((error: ApiError) => {
      if (error.status === 401) return null;
      throw error;
    }),
  login: (username: string, password: string) =>
    request<User>("POST", "/auth/session", { username, password }),
  logout: () => request<void>("DELETE", "/auth/session"),
  register: (data: Omit<NewUser, "role"> & { registration_key: string }) =>
    request<User>("POST", "/auth/register", data),
  checkRedirect: ({ client_id, redirect_uri }: RedirectRequest) =>
    request<{ host: string }>("GET", `/auth/authorize/target${query({ client_id, redirect_uri })}`),
  authorize: (data: RedirectRequest) =>
    request<{ redirect_to: string }>("POST", "/auth/authorize/approve", data),

  listUsers: (filters: UserFilters, cursor?: string) =>
    request<UserPage>("GET", `/users${query({ ...filters, cursor })}`),
  createUser: (data: NewUser) => request<User>("POST", "/users", data),
  updateUser: (id: string, changes: UserChanges) => request<User>("PATCH", `/users/${id}`, changes),
  deleteUser: (id: string) => request<void>("DELETE", `/users/${id}`),

  listKeys: () => request<RegistrationKey[]>("GET", "/auth/key"),
  createKey: (data: KeyChanges) =>
    request<RegistrationKey & { key: string }>("POST", "/auth/key", data),
  updateKey: (id: number, changes: KeyChanges) =>
    request<RegistrationKey>("PATCH", `/auth/key/${id}`, changes),
  cancelKey: (id: number) => request<void>("DELETE", `/auth/key/${id}`),

  listProjects: () => request<Project[]>("GET", "/projects"),
  createProject: (data: NewProject) => request<Project>("POST", "/projects", data),
  updateProject: (id: string, changes: Partial<NewProject>) =>
    request<Project>("PATCH", `/projects/${id}`, changes),
  deleteProject: (id: string) => request<void>("DELETE", `/projects/${id}`),
};
