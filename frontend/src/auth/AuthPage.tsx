import type { ComponentChildren } from "preact";
import { useEffect, useState } from "preact/hooks";

import { api, type ApiError, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Logo } from "../components/Logo";
import { goTo } from "../navigation";
import { useSubmit } from "../useSubmit";
import { LoginForm } from "./LoginForm";
import { readRedirectRequest } from "./redirect";
import { RegisterForm } from "./RegisterForm";

type State =
  | { step: "loading" }
  | { step: "invalid"; error: ApiError }
  /** `host` is where the user came from, if a project sent them here. */
  | { step: "ready"; user: User | null; host?: string };

/** The login and register pages, which send people back to the project they came from. */
export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [redirect] = useState(() => readRedirectRequest(window.location.search));
  const [state, setState] = useState<State>({ step: "loading" });

  useEffect(() => {
    // Checked before showing the form: nobody should type a password after following a bad link.
    Promise.all([redirect && api.checkRedirect(redirect), api.me()]).then(
      ([target, user]) => setState({ step: "ready", user, host: target?.host }),
      (error: ApiError) => setState({ step: "invalid", error }),
    );
  }, []);

  async function onLogin(user: User) {
    if (redirect) goTo((await api.authorize(redirect)).redirect_to);
    else if (user.role === "admin") goTo("/admin");
    else setState({ step: "ready", user });
  }

  if (state.step === "loading") return <Panel />;
  if (state.step === "invalid") {
    return (
      <Panel title="This link doesn't work">
        <ErrorMessage error={state.error} />
        <p class="muted">Go back to where you came from and try again.</p>
      </Panel>
    );
  }

  const { user, host } = state;
  if (user) {
    return (
      <Panel title={`Hi, ${user.username}`} host={host}>
        <SignedIn
          user={user}
          hasRedirect={redirect !== null}
          onContinue={() => onLogin(user)}
          onLogout={() => setState({ step: "ready", user: null, host })}
        />
      </Panel>
    );
  }
  const search = window.location.search; // keeps the redirect when switching pages
  return mode === "login" ? (
    <Panel
      title="Sign in"
      host={host}
      footer={
        <>
          Got a registration key? <a href={`/register${search}`}>Create an account</a>
        </>
      }
    >
      <LoginForm onLogin={onLogin} />
    </Panel>
  ) : (
    <Panel
      title="Create an account"
      host={host}
      footer={
        <>
          Already have an account? <a href={`/login${search}`}>Sign in</a>
        </>
      }
    >
      <RegisterForm onLogin={onLogin} />
    </Panel>
  );
}

interface PanelProps {
  title?: string;
  /** Where the user goes next, if a project sent them here. */
  host?: string;
  footer?: ComponentChildren;
  children?: ComponentChildren;
}

function Panel({ title, host, footer, children }: PanelProps) {
  return (
    <main class="auth">
      <Logo />
      <section class="panel" aria-busy={title === undefined}>
        <span class="corners" aria-hidden="true" />
        <header>
          <h1>{title ?? "\u00a0"}</h1>
          {host && (
            <span class="destination">
              continue to <code>{host}</code>
            </span>
          )}
        </header>
        <div class="content">{children}</div>
        {footer && <footer>{footer}</footer>}
      </section>
    </main>
  );
}

interface SignedInProps {
  user: User;
  hasRedirect: boolean;
  onContinue: () => Promise<void>;
  onLogout: () => void;
}

function SignedIn({ user, hasRedirect, onContinue, onLogout }: SignedInProps) {
  const proceed = useSubmit(onContinue);
  const logout = useSubmit(async () => {
    await api.logout();
    onLogout();
  });
  const canContinue = hasRedirect || user.role === "admin";
  return (
    <div class="stack">
      <ErrorMessage error={proceed.error ?? logout.error} />
      <p class="muted">You're signed in as {user.email}.</p>
      {canContinue && (
        <button class="primary" onClick={proceed.onSubmit} disabled={proceed.busy}>
          {hasRedirect ? "Continue" : "Open dashboard"}
        </button>
      )}
      <button onClick={logout.onSubmit} disabled={logout.busy}>
        {canContinue ? "Use another account" : "Sign out"}
      </button>
    </div>
  );
}
