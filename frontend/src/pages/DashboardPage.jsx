import React, { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { HotelRevenueChart, RoomTypeChart } from "../components/DataCharts";

export default function DashboardPage({ refreshSignal, onRegisterRefresh }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.getDashboard();
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  if (loading && !data) {
    return <div className="card">Loading live dashboard statistics from SQLite...</div>;
  }

  if (error && !data) {
    return (
      <div className="alert alert-error">
        <span>Failed to load dashboard: {error}</span>
        <button type="button" className="btn btn-sm" onClick={load}>
          Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Hotels</div>
          <div className="kpi-value">{data.total_hotels}</div>
          <div className="kpi-sub">Registered properties</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Rooms</div>
          <div className="kpi-value">{data.total_rooms}</div>
          <div className="kpi-sub">
            {data.active_rooms_count} active · {data.maintenance_rooms_count} maintenance
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Guests</div>
          <div className="kpi-value">{data.total_guests}</div>
          <div className="kpi-sub">Unique guest profiles</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Bookings</div>
          <div className="kpi-value">{data.total_bookings}</div>
          <div className="kpi-sub">
            {data.active_bookings} active · {data.cancelled_bookings} cancelled
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Bookings</div>
          <div className="kpi-value" style={{ color: "var(--primary)" }}>
            {data.active_bookings}
          </div>
          <div className="kpi-sub">Confirmed reservations</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Cancelled Bookings</div>
          <div className="kpi-value" style={{ color: "var(--danger)" }}>
            {data.cancelled_bookings}
          </div>
          <div className="kpi-sub">Non-blocking records</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Occupied Rooms (Today)</div>
          <div className="kpi-value" style={{ color: "var(--warning)" }}>
            {data.currently_occupied_rooms}
          </div>
          <div className="kpi-sub">As of {data.as_of_date}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Available Rooms (Today)</div>
          <div className="kpi-value" style={{ color: "var(--success)" }}>
            {data.available_rooms}
          </div>
          <div className="kpi-sub">Ready for check-in</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Booking Revenue</div>
          <div className="kpi-value">₹{data.total_booking_revenue.toLocaleString()}</div>
          <div className="kpi-sub">From active bookings</div>
        </div>
      </div>

      <div className="charts-grid">
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Live Revenue by Hotel</h2>
          </div>
          <HotelRevenueChart data={data.revenue_by_hotel} />
        </div>
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Room Inventory & Avg Price by Type</h2>
          </div>
          <RoomTypeChart data={data.rooms_by_type} />
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Recent Bookings (Live SQLite)</h2>
        </div>
        {data.recent_bookings.length === 0 ? (
          <div className="empty-state">No bookings found in the database.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Hotel</th>
                  <th>Room</th>
                  <th>Guest</th>
                  <th>Check-In</th>
                  <th>Check-Out</th>
                  <th>Amount</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_bookings.map((b) => (
                  <tr key={b.booking_id}>
                    <td>#{b.booking_id}</td>
                    <td>{b.hotel_name}</td>
                    <td>{b.room_number}</td>
                    <td>{b.guest_name}</td>
                    <td>{b.check_in_date}</td>
                    <td>{b.check_out_date}</td>
                    <td>₹{b.total_amount.toLocaleString()}</td>
                    <td>
                      <span
                        className={`badge ${
                          b.status === "Cancelled" ? "badge-danger" : "badge-success"
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
