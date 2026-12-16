import React from "react";

export function HotelRevenueChart({ data }) {
  if (!data || data.length === 0) {
    return <div className="empty-state">No hotel revenue data available.</div>;
  }

  const maxRev = Math.max(...data.map((d) => d.revenue), 1);

  return (
    <div>
      {data.map((item) => {
        const pct = Math.max(2, Math.round((item.revenue / maxRev) * 100));
        return (
          <div key={item.hotel_id} style={{ marginBottom: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
              <span>
                <strong>{item.hotel_name}</strong>{" "}
                <span style={{ color: "var(--text-muted)" }}>({item.city})</span>
              </span>
              <span>
                <strong>₹{item.revenue.toLocaleString()}</strong>{" "}
                <span style={{ color: "var(--text-muted)" }}>({item.active_bookings} active)</span>
              </span>
            </div>
            <div style={{ background: "#e2e8f0", borderRadius: 6, height: 12, overflow: "hidden" }}>
              <div
                style={{
                  width: `${item.revenue === 0 ? 0 : pct}%`,
                  height: "100%",
                  background: "var(--primary)",
                  transition: "width 0.3s ease",
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function RoomTypeChart({ data }) {
  if (!data || data.length === 0) {
    return <div className="empty-state">No room inventory data available.</div>;
  }

  const maxCount = Math.max(...data.map((d) => d.count), 1);
  const colors = ["#1d4ed8", "#047857", "#7c3aed", "#b45309", "#0f766e"];

  return (
    <div>
      {data.map((item, idx) => {
        const pct = Math.max(4, Math.round((item.count / maxCount) * 100));
        return (
          <div key={item.room_type} style={{ marginBottom: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
              <span>
                <strong>{item.room_type}</strong>
              </span>
              <span>
                <strong>{item.count}</strong> room(s) · Avg ₹{item.avg_price.toLocaleString()}
              </span>
            </div>
            <div style={{ background: "#e2e8f0", borderRadius: 6, height: 12, overflow: "hidden" }}>
              <div
                style={{
                  width: `${pct}%`,
                  height: "100%",
                  background: colors[idx % colors.length],
                  transition: "width 0.3s ease",
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
