import { useState } from "preact/hooks";

import { api, type Role, type User } from "../api";
import { PASSWORD_HINT } from "../auth/RegisterForm";
import { FormDialog } from "../components/Dialog";
import { Field, Select } from "../components/Field";
import { useSubmit } from "../useSubmit";

interface DialogEvents {
  onDone: () => void;
  onClose: () => void;
}

/** Creates a user or, if one is given, edits it. */
export function UserDialog({
  user,
  isSelf,
  onDone,
  onClose,
}: DialogEvents & { user?: User; isSelf?: boolean }) {
  const [username, setUsername] = useState(user?.username ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>(user?.role ?? "user");
  const [isActive, setIsActive] = useState(user?.is_active ?? true);
  const form = useSubmit(async () => {
    if (user) {
      const changes = { username, email, role, is_active: isActive };
      await api.updateUser(user.id, password ? { ...changes, password } : changes);
    } else {
      await api.createUser({ username, email, password, role });
    }
    onDone();
  });
  const fields = form.error?.fields ?? {};

  return (
    <FormDialog
      {...form}
      title={user ? `Edit ${user.username}` : "New user"}
      submitLabel={user ? "Save" : "Create user"}
      onClose={onClose}
    >
      <Field
        label="Username"
        value={username}
        onValue={setUsername}
        error={fields.username}
        autocomplete="off"
        maxLength={16}
        required
      />
      <Field
        label="Email"
        type="email"
        value={email}
        onValue={setEmail}
        error={fields.email}
        autocomplete="off"
        maxLength={64}
        required
      />
      <Field
        label={user ? "New password" : "Password"}
        type="password"
        value={password}
        onValue={setPassword}
        error={fields.password}
        hint={
          user ? "Leave empty to keep it. A new one logs the user out everywhere." : PASSWORD_HINT
        }
        autocomplete="new-password"
        maxLength={256}
        required={!user}
      />
      <Select
        label="Role"
        value={role}
        options={{ user: "User", admin: "Admin" }}
        onValue={setRole}
        disabled={isSelf}
      />
      {user && (
        <label class="checkbox">
          <input
            type="checkbox"
            checked={isActive}
            disabled={isSelf}
            onChange={(event) => setIsActive(event.currentTarget.checked)}
          />
          Active (can sign in)
        </label>
      )}
    </FormDialog>
  );
}

export function DeleteUserDialog({ user, onDone, onClose }: DialogEvents & { user: User }) {
  const form = useSubmit(async () => {
    await api.deleteUser(user.id);
    onDone();
  });
  return (
    <FormDialog
      {...form}
      title={`Delete ${user.username}?`}
      submitLabel="Delete user"
      danger
      onClose={onClose}
    >
      <p>
        This permanently removes the account <strong>{user.username}</strong> ({user.email}). To
        only block sign-in, edit the user and turn off “Active” instead.
      </p>
    </FormDialog>
  );
}
