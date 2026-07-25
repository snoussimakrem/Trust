import { useEffect, useState } from "react";

import { apiClient } from "@/api/client";
import { Dispute, DisputeStatus } from "@/api/types";

const STATUSES: DisputeStatus[] = ["pending", "ai_negotiating", "resolved"];

function statusPillClass(status: DisputeStatus) {
  if (status === "resolved") return "pill success";
  if (status === "pending") return "pill danger";
  return "pill";
}

export default function DisputesPage() {
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [statusFilter, setStatusFilter] = useState<DisputeStatus | "">("");
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await apiClient.get<Dispute[]>("/api/admin/disputes", {
        params: statusFilter ? { status: statusFilter } : undefined,
      });
      setDisputes(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  return (
    <div>
      <div className="page-title">Dispute Resolution</div>

      <div className="toolbar">
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value as DisputeStatus | "")}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <button onClick={load}>Refresh</button>
      </div>

      {loading ? (
        <div className="empty-state">Loading…</div>
      ) : disputes.length === 0 ? (
        <div className="empty-state">No disputes found.</div>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Order</th>
              <th>Status</th>
              <th>AI Proposal</th>
              <th>Final Action</th>
              <th>Opened</th>
            </tr>
          </thead>
          <tbody>
            {disputes.map((d) => (
              <tr key={d.id}>
                <td>{d.order_id.slice(0, 8)}</td>
                <td>
                  <span className={statusPillClass(d.status)}>{d.status}</span>
                </td>
                <td>{d.proposed_solution?.summary ?? "—"}</td>
                <td>{d.final_action ?? "—"}</td>
                <td>{new Date(d.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
