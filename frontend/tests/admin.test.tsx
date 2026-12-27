import { render, screen, waitFor, within } from "@testing-library/preact";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import AdminPage from "../src/admin/AdminPage";
import { goTo } from "../src/navigation";
import { ADMIN, fakeBackend, makeUser, NOT_LOGGED_IN } from "./backend";

const click = async (name: string) => userEvent.click(await screen.findByRole("button", { name }));

const usersPage = (
  names: string[],
  next_cursor: string | null = null,
  total: number | null = 2,
) => ({
  body: {
    items: names.map((name) => makeUser({ id: name, email: `${name}@example.com` })),
    next_cursor,
    total,
  },
});

test.each([
  ["visitors", NOT_LOGGED_IN],
  ["normal users", { body: makeUser() }],
])("%s are sent to the login page", async (_, me) => {
  const requests = fakeBackend({ "GET /users/me": me });
  render(<AdminPage />);
  await waitFor(() => expect(goTo).toHaveBeenCalledWith("/login"));
  expect(requests).toHaveLength(1);
});

test("an ended session leads to the login page", async () => {
  fakeBackend({ "GET /users/me": { body: ADMIN }, "GET /users": NOT_LOGGED_IN });
  render(<AdminPage />);
  await waitFor(() => expect(goTo).toHaveBeenCalledWith("/login"));
});

test("pages can be browsed forwards and backwards", async () => {
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /users": (_, url) =>
      url.searchParams.get("cursor") === "next"
        ? usersPage(["bob"], null, null)
        : usersPage(["alice"], "next"),
  });
  render(<AdminPage />);
  expect(await screen.findByText("alice@example.com")).toBeTruthy();
  await click("Next");
  expect(await screen.findByText("bob@example.com")).toBeTruthy();
  expect(screen.getByText("Page 2")).toBeTruthy();
  expect(screen.getByText("2 users")).toBeTruthy(); // kept from the first page
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Next" }).disabled).toBe(true);
  await click("Previous");
  expect(await screen.findByText("alice@example.com")).toBeTruthy();
  expect(requests.map((r) => r.query)).toEqual(["", "", "?cursor=next", ""]);
});

test("search and filters go back to the first page", async () => {
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /users": usersPage(["alice"], "next"),
  });
  render(<AdminPage />);
  await click("Next");
  await userEvent.type(screen.getByLabelText("Search users"), "a&b");
  await waitFor(() => expect(requests.at(-1)?.query).toBe("?search=a%26b"));
  await userEvent.selectOptions(screen.getByLabelText("Status"), "Inactive");
  await waitFor(() => expect(requests.at(-1)?.query).toBe("?search=a%26b&is_active=false"));
});

test("editing sends the changes, and a password only if given", async () => {
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /users": usersPage(["alice"]),
    "PATCH /users/alice": { body: makeUser() },
  });
  render(<AdminPage />);
  const changes = {
    email: "alice@example.com",
    role: "admin",
    is_active: false,
  };

  await click("Edit alice@example.com");
  await userEvent.selectOptions(within(screen.getByRole("dialog")).getByLabelText("Role"), "Admin");
  await userEvent.click(screen.getByLabelText("Active (can sign in)"));
  await click("Save");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(requests.find((r) => r.route.startsWith("PATCH"))?.body).toEqual(changes);

  await click("Edit alice@example.com");
  await userEvent.type(screen.getByLabelText("New password"), "N3w-password");
  await click("Save");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  const last = requests.filter((r) => r.route.startsWith("PATCH")).at(-1);
  expect(last?.body.password).toBe("N3w-password");
});

test("admins can't delete, demote or deactivate themselves", async () => {
  fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /users": { body: { items: [ADMIN], next_cursor: null, total: 1 } },
  });
  render(<AdminPage />);
  const button = await screen.findByRole<HTMLButtonElement>("button", {
    name: "Delete admin@example.com",
  });
  expect(button.disabled).toBe(true);
  await click("Edit admin@example.com");
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByLabelText<HTMLSelectElement>("Role").disabled).toBe(true);
  expect(dialog.getByLabelText<HTMLInputElement>("Active (can sign in)").disabled).toBe(true);
});

test("deleting needs a confirmation, and errors stay visible", async () => {
  let allowed = false;
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /users": usersPage(["alice"]),
    "DELETE /users/alice": () =>
      allowed ? { status: 204 } : { status: 409, body: { detail: "Not possible" } },
  });
  render(<AdminPage />);
  await click("Delete alice@example.com");
  expect(requests.some((r) => r.route.startsWith("DELETE"))).toBe(false);
  await click("Delete user");
  expect((await screen.findByRole("alert")).textContent).toBe("Not possible");
  allowed = true;
  await click("Delete user");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

const inDays = (days: number) => new Date(Date.now() + days * 86_400_000).toISOString();
const KEY = { id: 3, note: "for Bob", created_at: inDays(-1), expires_at: inDays(5.5) };

test("a new key is shown once", async () => {
  window.history.replaceState(null, "", "/admin#keys");
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /auth/key": { body: [KEY] },
    "POST /auth/key": { status: 201, body: { ...KEY, key: "secret-key" } },
  });
  render(<AdminPage />);
  expect(await screen.findByText("expires in 6 days")).toBeTruthy();
  await click("New key");
  await userEvent.type(screen.getByLabelText("Note"), "for Eve");
  await click("Create key");
  expect(await screen.findByText("secret-key")).toBeTruthy();
  const created = requests.find((r) => r.route === "POST /auth/key");
  expect(created?.body).toEqual({ note: "for Eve", expires_in_days: 7 });
  await click("Done");
  expect(screen.queryByText("secret-key")).toBeNull();
});

test("editing only a key's note leaves its expiry alone", async () => {
  window.history.replaceState(null, "", "/admin#keys");
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /auth/key": { body: [KEY] },
    "PATCH /auth/key/3": { body: KEY },
    "DELETE /auth/key/3": { status: 204 },
  });
  render(<AdminPage />);
  await click("Edit key 3");
  await userEvent.clear(screen.getByLabelText("Note"));
  await click("Save");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(requests.find((r) => r.route.startsWith("PATCH"))?.body).toEqual({ note: null });

  await click("Delete key 3");
  await click("Delete key");
  await waitFor(() => expect(requests.some((r) => r.route === "DELETE /auth/key/3")).toBe(true));
});

test("projects can be added, edited and deleted", async () => {
  window.history.replaceState(null, "", "/admin#projects");
  const project = {
    id: "p1",
    name: "App",
    redirect_uri: "https://a.com/cb",
    created_at: inDays(0),
  };
  const requests = fakeBackend({
    "GET /users/me": { body: ADMIN },
    "GET /projects": { body: [project] },
    "POST /projects": (body) =>
      body.redirect_uri.startsWith("https")
        ? { status: 201, body: project }
        : { status: 422, body: { detail: [{ loc: ["body", "redirect_uri"], msg: "Use https" }] } },
    "PATCH /projects/p1": { body: project },
    "DELETE /projects/p1": { status: 204 },
  });
  const closed = () => waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  render(<AdminPage />);
  expect(await screen.findByText("https://a.com/cb")).toBeTruthy();

  await click("New project");
  await userEvent.type(screen.getByLabelText("Name"), "New");
  await userEvent.type(screen.getByLabelText("Callback address"), "http://b.com");
  await click("Add project");
  expect(await screen.findByText("Use https")).toBeTruthy();
  await userEvent.clear(screen.getByLabelText("Callback address"));
  await userEvent.type(screen.getByLabelText("Callback address"), " https://b.com ");
  await click("Add project");
  await closed();
  expect(requests.filter((r) => r.route === "POST /projects").at(-1)?.body).toEqual({
    name: "New",
    redirect_uri: "https://b.com",
  });

  await click("Edit App");
  await userEvent.type(screen.getByLabelText("Name"), "2");
  await click("Save");
  await closed();
  expect(requests.find((r) => r.route === "PATCH /projects/p1")?.body.name).toBe("App2");

  await click("Delete App");
  await click("Delete project");
  await closed();
  expect(requests.some((r) => r.route === "DELETE /projects/p1")).toBe(true);
});
