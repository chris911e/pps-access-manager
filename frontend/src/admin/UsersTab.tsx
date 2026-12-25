import { useEffect, useState } from "preact/hooks";

import { api, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Select } from "../components/Field";
import { formatDate, formatDateTime, plural } from "../format";
import { DeleteUserDialog, UserDialog } from "./UserDialogs";
import { useLoad } from "./useLoad";

type Open = { dialog: "create" } | { dialog: "edit" | "delete"; user: User } | null;

const ROLES = { "": "All roles", admin: "Admins", user: "Users" };
const STATUSES = { "": "Any status", true: "Active", false: "Inactive" };

export function UsersTab({ admin }: { admin: User }) {
  const [searchInput, setSearchInput] = useState("");
  const [filters, setFilters] = useState({ search: "", role: "", is_active: "" });
  // The cursors of the pages visited so far, so that "Previous" can go back.
  const [cursors, setCursors] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [open, setOpen] = useState<Open>(null);

  const { data, error, reload } = useLoad(async () => {
    const page = await api.listUsers(filters, cursors.at(-1));
    if (page.total !== null) setTotal(page.total);
    return page;
  }, [filters, cursors]);

  function filter(changes: Partial<typeof filters>) {
    setFilters((current) => ({ ...current, ...changes }));
    setCursors([]);
  }

  useEffect(() => {
    if (searchInput.trim() === filters.search) return;
    const timer = setTimeout(() => filter({ search: searchInput.trim() }), 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  function onDone() {
    setOpen(null);
    // The first page also refreshes the total, and shows a newly created user.
    if (cursors.length && open?.dialog !== "edit") setCursors([]);
    else reload();
  }

  const nextCursor = data?.next_cursor;
  return (
    <>
      <div class="toolbar">
        <input
          type="search"
          aria-label="Search users"
          placeholder="Search username or email"
          maxLength={64}
          value={searchInput}
          onInput={(event) => setSearchInput(event.currentTarget.value)}
        />
        <Select
          label="Role"
          hideLabel
          options={ROLES}
          value={filters.role as keyof typeof ROLES}
          onValue={(role) => filter({ role })}
        />
        <Select
          label="Status"
          hideLabel
          options={STATUSES}
          value={filters.is_active as "" | "true" | "false"}
          onValue={(is_active) => filter({ is_active })}
        />
        <button class="primary" onClick={() => setOpen({ dialog: "create" })}>
          New user
        </button>
      </div>
      <ErrorMessage error={error} />
      {data && (
        <section class="box">
          <header>{plural(total, "user")}</header>
          <table>
            <thead class="visually-hidden">
              <tr>
                <th>User</th>
                <th>Role and status</th>
                <th>Joined</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((user) => (
                <tr key={user.id}>
                  <td class="main">
                    <strong>{user.username}</strong>
                    <span class="muted">{user.email}</span>
                  </td>
                  <td>
                    {user.role === "admin" && <span class="label accent">admin</span>}
                    {!user.is_active && <span class="label">inactive</span>}
                  </td>
                  <td class="muted" title={formatDateTime(user.created_at)}>
                    joined {formatDate(user.created_at)}
                  </td>
                  <td class="buttons">
                    <button
                      aria-label={`Edit ${user.username}`}
                      onClick={() => setOpen({ dialog: "edit", user })}
                    >
                      Edit
                    </button>
                    <button
                      class="danger"
                      aria-label={`Delete ${user.username}`}
                      disabled={user.id === admin.id}
                      onClick={() => setOpen({ dialog: "delete", user })}
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.items.length === 0 && <p class="empty muted">No users match.</p>}
        </section>
      )}
      {(cursors.length > 0 || nextCursor) && (
        <nav class="pager" aria-label="Pages">
          <button disabled={cursors.length === 0} onClick={() => setCursors(cursors.slice(0, -1))}>
            Previous
          </button>
          <span class="muted">Page {cursors.length + 1}</span>
          <button
            disabled={!nextCursor}
            onClick={() => nextCursor && setCursors([...cursors, nextCursor])}
          >
            Next
          </button>
        </nav>
      )}
      {open?.dialog === "create" && <UserDialog onDone={onDone} onClose={() => setOpen(null)} />}
      {open?.dialog === "edit" && (
        <UserDialog
          user={open.user}
          isSelf={open.user.id === admin.id}
          onDone={onDone}
          onClose={() => setOpen(null)}
        />
      )}
      {open?.dialog === "delete" && (
        <DeleteUserDialog user={open.user} onDone={onDone} onClose={() => setOpen(null)} />
      )}
    </>
  );
}
