import { useState } from "preact/hooks";

import { api, type RegistrationKey } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { daysUntil, formatDate, formatDateTime, plural } from "../format";
import { CancelKeyDialog, KeyDialog, NewKeyDialog } from "./KeyDialogs";
import { useLoad } from "./useLoad";

type Open =
  | { dialog: "create" }
  | { dialog: "edit" | "cancel"; entry: RegistrationKey }
  | { dialog: "created"; key: string }
  | null;

export function KeysTab() {
  const [open, setOpen] = useState<Open>(null);
  const { data, error, reload } = useLoad(api.listKeys, []);
  const onClose = () => setOpen(null);

  /** `key` is the new key in plain text, if one was created. */
  function onDone(key?: string) {
    setOpen(key ? { dialog: "created", key } : null);
    reload();
  }

  return (
    <>
      <div class="toolbar">
        <p class="muted">Each key lets one person create an account.</p>
        <button class="primary" onClick={() => setOpen({ dialog: "create" })}>
          New key
        </button>
      </div>
      <ErrorMessage error={error} />
      {data && (
        <section class="box">
          <header>{plural(data.length, "active key")}</header>
          <table>
            <thead class="visually-hidden">
              <tr>
                <th>Key</th>
                <th>Expires</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.map((entry) => (
                <tr key={entry.id}>
                  <td class="main">
                    <strong>
                      <span class="muted mono">#{entry.id}</span> {entry.note ?? "No note"}
                    </strong>
                    <span class="muted">created {formatDate(entry.created_at)}</span>
                  </td>
                  <td class="muted" title={formatDateTime(entry.expires_at)}>
                    expires in {plural(daysUntil(entry.expires_at), "day")}
                  </td>
                  <td class="buttons">
                    <button
                      aria-label={`Edit key ${entry.id}`}
                      onClick={() => setOpen({ dialog: "edit", entry })}
                    >
                      Edit
                    </button>
                    <button
                      class="danger"
                      aria-label={`Delete key ${entry.id}`}
                      onClick={() => setOpen({ dialog: "cancel", entry })}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.length === 0 && (
            <p class="empty muted">No active keys. Create one to invite someone.</p>
          )}
        </section>
      )}
      {open?.dialog === "create" && <KeyDialog onDone={onDone} onClose={onClose} />}
      {open?.dialog === "edit" && (
        <KeyDialog entry={open.entry} onDone={onDone} onClose={onClose} />
      )}
      {open?.dialog === "cancel" && (
        <CancelKeyDialog entry={open.entry} onDone={onDone} onClose={onClose} />
      )}
      {open?.dialog === "created" && <NewKeyDialog value={open.key} onClose={onClose} />}
    </>
  );
}
