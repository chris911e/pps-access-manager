import { useEffect, useState } from "preact/hooks";

import { api, type ApiError, type User } from "../api";
import { ErrorMessage } from "../components/Dialog";
import { Logo } from "../components/Logo";
import { goTo } from "../navigation";
import { KeysTab } from "./KeysTab";
import { ProjectsTab } from "./ProjectsTab";
import { UsersTab } from "./UsersTab";

const TABS = { "#users": "Users", "#keys": "Registration keys", "#projects": "Projects" };
type Tab = keyof typeof TABS;

function currentTab(): Tab {
  const { hash } = window.location;
  return hash in TABS ? (hash as Tab) : "#users";
}

export default function AdminPage() {
  const [admin, setAdmin] = useState<User | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [tab, setTab] = useState(currentTab);

  useEffect(() => {
    // Only for display. The backend checks the role on every request.
    api.me().then((user) => (user?.role === "admin" ? setAdmin(user) : goTo("/login")), setError);
    const onHashChange = () => setTab(currentTab());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  if (error)
    return (
      <main class="page">
        <ErrorMessage error={error} />
      </main>
    );
  if (!admin) return null;
  return (
    <>
      <header class="topbar">
        <div class="bar">
          <Logo />
          <span class="muted">{admin.username}</span>
          <button onClick={() => api.logout().then(() => goTo("/login"), setError)}>
            Sign out
          </button>
        </div>
        <nav class="tabs" aria-label="Dashboard">
          {Object.entries(TABS).map(([hash, label]) => (
            <a key={hash} href={hash} aria-current={tab === hash ? "page" : undefined}>
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main class="page">
        {tab === "#users" && <UsersTab admin={admin} />}
        {tab === "#keys" && <KeysTab />}
        {tab === "#projects" && <ProjectsTab />}
      </main>
    </>
  );
}
