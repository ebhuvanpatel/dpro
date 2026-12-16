import React from "react";
import {
  Building2,
  BedDouble,
  Users,
  CalendarCheck,
  Terminal,
  Database,
  LayoutDashboard,
  RefreshCw,
} from "lucide-react";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "hotels", label: "Hotels", icon: Building2 },
  { id: "rooms", label: "Rooms", icon: BedDouble },
  { id: "guests", label: "Guests", icon: Users },
  { id: "bookings", label: "Bookings", icon: CalendarCheck },
  { id: "sql", label: "SQL Queries (1-10)", icon: Terminal },
  { id: "explorer", label: "Database Explorer", icon: Database },
];

export default function Layout({ activePage, onNavigate, dbStatus, pageTitle, onRefresh, refreshing, children }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">
            <Building2 size={20} />
            <span>Hotel DBMS</span>
          </div>
          <div className="brand-sub">FastAPI · SQLAlchemy · SQLite</div>
        </div>
        <nav className="nav-list" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-btn ${activePage === item.id ? "active" : ""}`}
                onClick={() => onNavigate(item.id)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="sidebar-footer">
          <div className={`db-pill ${dbStatus.ok ? "ok" : "err"}`}>
            <span>
              {dbStatus.ok
                ? dbStatus.dialect === "postgresql"
                  ? "● PostgreSQL Connected"
                  : "● SQLite Connected"
                : "● Backend Offline"}
            </span>
          </div>
          {dbStatus.database && (
            <div style={{ marginTop: 8, wordBreak: "break-all", fontSize: 11 }}>{dbStatus.database}</div>
          )}
        </div>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <h1>{pageTitle}</h1>
          {onRefresh && (
            <button type="button" className="btn" onClick={onRefresh} disabled={refreshing}>
              <RefreshCw size={15} />
              <span>{refreshing ? "Refreshing..." : "Refresh"}</span>
            </button>
          )}
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
