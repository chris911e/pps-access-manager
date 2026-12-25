import { useState } from "preact/hooks";

import { api, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Field } from "../components/Field";
import { useSubmit } from "../useSubmit";

export function LoginForm({ onLogin }: { onLogin: (user: User) => Promise<void> }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, onSubmit } = useSubmit(async () => {
    await onLogin(await api.login(username, password));
  });

  return (
    <form onSubmit={onSubmit}>
      <ErrorMessage error={error} />
      <Field
        label="Username"
        value={username}
        onValue={setUsername}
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
