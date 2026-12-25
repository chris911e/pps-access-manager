import { render } from "preact";
import { lazy, Suspense } from "preact/compat";

import { AuthPage } from "./auth/AuthPage";
import "./styles.css";

// Loaded only on /admin, which keeps the login page small.
const AdminPage = lazy(() => import("./admin/AdminPage"));

function App() {
  switch (window.location.pathname) {
    case "/admin":
      return (
        <Suspense fallback={null}>
          <AdminPage />
        </Suspense>
      );
    case "/register":
      return <AuthPage mode="register" />;
    default:
      return <AuthPage mode="login" />;
  }
}

render(<App />, document.getElementById("app")!);
