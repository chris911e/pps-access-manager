import { render, screen, waitFor } from "@testing-library/preact";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";

import { AuthPage } from "../src/auth/AuthPage";
import { goTo } from "../src/navigation";
import { ADMIN, fakeBackend, makeUser, NOT_LOGGED_IN } from "./backend";

const CALLBACK = "https://app.example.com/callback";
const CHALLENGE = "c".repeat(43);
const QUERY = `?${new URLSearchParams({ client_id: "p1", redirect_uri: CALLBACK, code_challenge: CHALLENGE, state: "xyz" })}`;

const redirectRoutes = {
  "GET /auth/authorize/target": { body: { host: "app.example.com" } },
  "POST /auth/authorize/approve": { body: { redirect_to: `${CALLBACK}?code=abc&state=xyz` } },
};

async function signIn() {
  await userEvent.type(await screen.findByLabelText("Username"), "alice");
  await userEvent.type(screen.getByLabelText("Password"), "S3cret-pass");
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

test("signing in sends the user back to the project they came from", async () => {
  window.history.replaceState(null, "", `/login${QUERY}`);
  const requests = fakeBackend({
    "GET /users/me": NOT_LOGGED_IN,
    "POST /auth/session": { body: makeUser() },
    ...redirectRoutes,
  });
  render(<AuthPage mode="login" />);
  expect(await screen.findByText("app.example.com")).toBeTruthy();
  await signIn();

  await waitFor(() => expect(goTo).toHaveBeenCalledWith(`${CALLBACK}?code=abc&state=xyz`));
  expect(requests.find((r) => r.route === "POST /auth/session")?.body).toEqual({
    username: "alice",
    password: "S3cret-pass",
  });
  expect(requests.at(-1)?.body).toEqual({
    client_id: "p1",
    redirect_uri: CALLBACK,
    code_challenge: CHALLENGE,
    state: "xyz",
  });
  expect(requests.every((r) => r.headers["X-Requested-With"])).toBe(true);
});

test("a refused redirect address shows an error instead of the form", async () => {
  window.history.replaceState(null, "", "/login?redirect_uri=https://evil.example.com");
  fakeBackend({
    "GET /users/me": NOT_LOGGED_IN,
    "GET /auth/authorize/target": {
      status: 400,
      body: { detail: "This redirect address is not allowed" },
    },
  });
  render(<AuthPage mode="login" />);
  expect((await screen.findByRole("alert")).textContent).toContain("not allowed");
  expect(screen.queryByLabelText("Password")).toBeNull();
});

test("wrong credentials show the backend's message", async () => {
  fakeBackend({
    "GET /users/me": NOT_LOGGED_IN,
    "POST /auth/session": { status: 401, body: { detail: "Incorrect username or password" } },
  });
  render(<AuthPage mode="login" />);
  await signIn();
  expect((await screen.findByRole("alert")).textContent).toBe("Incorrect username or password");
  expect(goTo).not.toHaveBeenCalled();
});

test("without a redirect, admins go to the dashboard and users stay", async () => {
  fakeBackend({ "GET /users/me": NOT_LOGGED_IN, "POST /auth/session": { body: ADMIN } });
  const { unmount } = render(<AuthPage mode="login" />);
  await signIn();
  await waitFor(() => expect(goTo).toHaveBeenCalledWith("/admin"));
  unmount();

  fakeBackend({ "GET /users/me": NOT_LOGGED_IN, "POST /auth/session": { body: makeUser() } });
  render(<AuthPage mode="login" />);
  await signIn();
  expect(await screen.findByText("Hi, alice")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Open dashboard" })).toBeNull();
});

test("a signed-in user continues with one click or switches accounts", async () => {
  window.history.replaceState(null, "", `/login${QUERY}`);
  fakeBackend({
    "GET /users/me": { body: makeUser() },
    "DELETE /auth/session": { status: 204 },
    ...redirectRoutes,
  });
  render(<AuthPage mode="login" />);
  await userEvent.click(await screen.findByRole("button", { name: "Continue" }));
  await waitFor(() => expect(goTo).toHaveBeenCalledWith(`${CALLBACK}?code=abc&state=xyz`));

  await userEvent.click(screen.getByRole("button", { name: "Use another account" }));
  expect(await screen.findByLabelText("Password")).toBeTruthy();
});

async function fillRegistration() {
  await userEvent.type(await screen.findByLabelText("Registration key"), " the-key ");
  await userEvent.type(screen.getByLabelText("Username"), "alice");
  await userEvent.type(screen.getByLabelText("Email"), "alice@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "S3cret-pass");
  await userEvent.click(screen.getByRole("button", { name: "Create account" }));
}

test("registering signs in and redirects", async () => {
  window.history.replaceState(null, "", `/register${QUERY}`);
  const requests = fakeBackend({
    "GET /users/me": NOT_LOGGED_IN,
    "POST /auth/register": { status: 201, body: makeUser() },
    "POST /auth/session": { body: makeUser() },
    ...redirectRoutes,
  });
  render(<AuthPage mode="register" />);
  const loginLink = await screen.findByRole("link", { name: "Sign in" });
  expect(loginLink.getAttribute("href")).toBe(`/login${QUERY}`);
  await fillRegistration();

  await waitFor(() => expect(goTo).toHaveBeenCalledWith(`${CALLBACK}?code=abc&state=xyz`));
  expect(requests.find((r) => r.route === "POST /auth/register")?.body.registration_key).toBe(
    "the-key",
  );
});

test("registration errors appear at their fields", async () => {
  const msg = "Password must contain at least 1 special character";
  fakeBackend({
    "GET /users/me": NOT_LOGGED_IN,
    "POST /auth/register": {
      status: 422,
      body: { detail: [{ loc: ["body", "password"], msg }] },
    },
  });
  render(<AuthPage mode="register" />);
  await fillRegistration();
  expect(await screen.findByText(msg)).toBeTruthy();
  expect(screen.getByLabelText("Password").getAttribute("aria-invalid")).toBe("true");
});
