import { useState } from "preact/hooks";

import { api, type RegistrationKey } from "../api";
import { CopyButton } from "../components/CopyButton";
import { Dialog, FormDialog } from "../components/Dialog";
import { Field } from "../components/Field";
import { daysUntil } from "../format";
import { useSubmit } from "../useSubmit";

const DEFAULT_DAYS = 7;

interface DialogEvents {
  onDone: (key?: string) => void;
  onClose: () => void;
}

/** Creates a key or, if one is given, edits it. */
export function KeyDialog({ entry, onDone, onClose }: DialogEvents & { entry?: RegistrationKey }) {
  const initialDays = String(entry ? Math.max(1, daysUntil(entry.expires_at)) : DEFAULT_DAYS);
  const [note, setNote] = useState(entry?.note ?? "");
  const [days, setDays] = useState(initialDays);
  const form = useSubmit(async () => {
    const changes = { note: note.trim() || null, expires_in_days: Number(days) };
    if (!entry) return onDone((await api.createKey(changes)).key);
    // Sending unchanged days would push the expiry to the end of the day count.
    await api.updateKey(entry.id, days === initialDays ? { note: changes.note } : changes);
    onDone();
  });
  const fields = form.error?.fields ?? {};

  return (
    <FormDialog
      {...form}
      title={entry ? `Edit key #${entry.id}` : "New registration key"}
      submitLabel={entry ? "Save" : "Create key"}
      onClose={onClose}
    >
      <Field
        label="Note"
        value={note}
        onValue={setNote}
        error={fields.note}
        hint="Who is it for? Only admins see this."
        maxLength={100}
      />
      <Field
        label="Expires in days"
        type="number"
        min={1}
        max={90}
        value={days}
        onValue={setDays}
        error={fields.expires_in_days}
        hint="Counted from now, up to 90."
        required
      />
    </FormDialog>
  );
}

export function CancelKeyDialog({
  entry,
  onDone,
  onClose,
}: DialogEvents & { entry: RegistrationKey }) {
  const form = useSubmit(async () => {
    await api.cancelKey(entry.id);
    onDone();
  });
  return (
    <FormDialog
      {...form}
      title={`Delete key #${entry.id}?`}
      submitLabel="Delete key"
      danger
      onClose={onClose}
    >
      <p>
        {entry.note ? `“${entry.note}”` : "This key"} can no longer be used to register. This can't
        be undone.
      </p>
    </FormDialog>
  );
}

export function NewKeyDialog({ value, onClose }: { value: string; onClose: () => void }) {
  return (
    <Dialog title="Your new key" onClose={onClose}>
      <p>Copy it now. For security, it is shown only once.</p>
      <code class="secret">{value}</code>
      <div class="actions">
        <CopyButton value={value} label="Copy" />
        <button class="primary" onClick={onClose}>
          Done
        </button>
      </div>
    </Dialog>
  );
}
