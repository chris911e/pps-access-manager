import { useState } from "preact/hooks";

import { api, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Field } from "../components/Field";
import { goTo } from "../navigation";
import { useSubmit } from "../useSubmit";

export const PASSWORD_HINT = "8+ characters, 1 uppercase, 1 symbol";

export function RegisterForm({ onLogin }: { onLogin: (user: User) => Promise<void> }) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [registrationKey, setRegistrationKey] = useState("");
  const { busy, error, onSubmit } = useSubmit(async () => {
    await api.register({ username, email, password, registration_key: registrationKey.trim() });
    try {
      await onLogin(await api.login(username, password));
    } catch {
      // The account exists and the key is used up, so submitting this form again can't work.
      goTo(`/login${window.location.search}`);
    }
  });

  return (
    <form onSubmit={onSubmit}>
      <ErrorMessage error={error} />
      <Field
        label="Registration key"
        value={registrationKey}
        onValue={setRegistrationKey}
        error={error?.fields.registration_key}
        autocomplete="off"
        spellcheck={false}
        class="mono"
        required
        autofocus
      />
      <Field
        label="Username"
        value={username}
        onValue={setUsername}
        error={error?.fields.username}
        autocomplete="username"
        autocapitalize="none"
        spellcheck={false}
        maxLength={16}
        required
      />
      <Field
        label="Email"
        type="email"
        value={email}
        onValue={setEmail}
        error={error?.fields.email}
        autocomplete="email"
        maxLength={64}
        required
      />
      <Field
        label="Password"
        type="password"
        value={password}
        onValue={setPassword}
        hint={PASSWORD_HINT}
        error={error?.fields.password}
        autocomplete="new-password"
        maxLength={256}
        required
      />
      <button class="primary" disabled={busy}>
        Create account
      </button>
    </form>
  );
}
