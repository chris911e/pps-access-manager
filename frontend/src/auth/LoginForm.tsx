import { useState } from "preact/hooks";

import { api, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Field } from "../components/Field";
import { useSubmit } from "../useSubmit";

export function LoginForm({ onLogin }: { onLogin: (user: User) => Promise<void> }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, onSubmit } = useSubmit(async () => {
    await onLogin(await api.login(email.trim(), password));
  });

  return (
    <form onSubmit={onSubmit}>
      <ErrorMessage error={error} />
      <Field
        // Not type="email": accounts created at startup may have any address.
        label="Email"
        inputMode="email"
        value={email}
        onValue={setEmail}
        autocomplete="username"
        autocapitalize="none"
        spellcheck={false}
        required
        autofocus
      />
      <Field
        label="Password"
        type="password"
        value={password}
        onValue={setPassword}
        autocomplete="current-password"
        required
      />
      <button class="primary" disabled={busy}>
        Sign in
      </button>
    </form>
  );
}
