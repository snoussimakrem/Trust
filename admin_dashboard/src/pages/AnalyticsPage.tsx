import { useEffect, useState } from "react";

import { apiClient } from "@/api/client";
import { Dispute, User } from "@/api/types";

export default function AnalyticsPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiClient.get<User[]>("/api/admin/users", { params: { limit: 200 } }),
      apiClient.get<Dispute[]>("/api/admin/disputes", { params: { limit: 200 } }),
    ])
      .then(([usersRes, disputesRes]) => {
        setUsers(usersRes.data);
        setDisputes(disputesRes.data);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="empty-state">Loading…</div>;

  const byRole = users.reduce<Record<string, number>>((acc, u) => {
    acc[u.role] = (acc[u.role] ?? 0) + 1;
    return acc;
  }, {});

  const avgTrustScore = users.length
    ? Math.round(users.reduce((sum, u) => sum + u.trust_score, 0) / users.length)
    : 0;

  const resolvedDisputes = disputes.filter((d) => d.status === "resolved").length;
  const openDisputes = disputes.length - resolvedDisputes;

  return (
    <div>
      <div className="page-title">Platform Analytics</div>

      <div className="stat-grid">
        <div className="stat-card">
          <div className="label">Total Users</div>
          <div className="value">{users.length}</div>
        </div>
        <div className="stat-card">
          <div className="label">Buyers / Sellers / Delivery</div>
          <div className="value">
            {byRole.buyer ?? 0} / {byRole.seller ?? 0} / {byRole.delivery ?? 0}
          </div>
        </div>
        <div className="stat-card">
          <div className="label">Average Trust Score</div>
          <div className="value">{avgTrustScore}</div>
        </div>
        <div className="stat-card">
          <div className="label">Open Disputes</div>
          <div className="value">{openDisputes}</div>
        </div>
        <div className="stat-card">
          <div className="label">Resolved Disputes</div>
          <div className="value">{resolvedDisputes}</div>
        </div>
      </div>

      <p style={{ color: "#5B6470", fontSize: 13 }}>
        Computed client-side from /api/admin/users and /api/admin/disputes. Wire in a dedicated
        /api/admin/analytics aggregate endpoint if this needs to scale past a couple hundred rows.
      </p>
    </div>
  );
}
