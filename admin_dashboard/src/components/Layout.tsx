import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";

export default function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <h1>VerifyEscrow</h1>
        <nav>
          <NavLink to="/users" className={({ isActive }) => (isActive ? "active" : "")}>
            Users
          </NavLink>
          <NavLink to="/disputes" className={({ isActive }) => (isActive ? "active" : "")}>
            Disputes
          </NavLink>
          <NavLink to="/analytics" className={({ isActive }) => (isActive ? "active" : "")}>
            Analytics
          </NavLink>
        </nav>
        <div className="logout" onClick={logout}>
          Log out ({user?.email})
        </div>
      </aside>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}
