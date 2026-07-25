import { useEffect, useState } from "react";

import { apiClient } from "@/api/client";
import { User, UserRole } from "@/api/types";

const ROLES: UserRole[] = ["buyer", "seller", "delivery", "admin"];

export default function UsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [roleFilter, setRoleFilter] = useState<UserRole | "">("");
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await apiClient.get<User[]>("/api/admin/users", {
        params: roleFilter ? { role: roleFilter } : undefined,
      });
      setUsers(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roleFilter]);

  const deactivate = async (userId: string) => {
    await apiClient.patch(`/api/admin/users/${userId}/deactivate`);
    load();
  };

  return (
    <div>
      <div className="page-title">User Management</div>

      <div className="toolbar">
        <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value as UserRole | "")}>
          <option value="">All roles</option>
          {ROLES.map((role) => (
            <option key={role} value={role}>
              {role}
            </option>
          ))}
        </select>
        <button onClick={load}>Refresh</button>
      </div>

      {loading ? (
        <div className="empty-state">Loading…</div>
      ) : users.length === 0 ? (
        <div className="empty-state">No users found.</div>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Trust Score</th>
              <th>Rank</th>
              <th>Status</th>
              <th>Joined</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>{u.full_name}</td>
                <td>{u.email}</td>
                <td>
                  <span className="pill">{u.role}</span>
                </td>
                <td>{u.trust_score}</td>
                <td>#{u.reputation_rank}</td>
                <td>
                  <span className={`pill ${u.is_active ? "success" : "danger"}`}>
                    {u.is_active ? "active" : "disabled"}
                  </span>
                </td>
                <td>{new Date(u.created_at).toLocaleDateString()}</td>
                <td>
                  {u.is_active && (
                    <button onClick={() => deactivate(u.id)}>Deactivate</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
