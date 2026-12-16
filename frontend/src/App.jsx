import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import Layout from "./components/Layout";
import ToastList from "./components/Toast";
import DashboardPage from "./pages/DashboardPage";
import HotelsPage from "./pages/HotelsPage";
import RoomsPage from "./pages/RoomsPage";
import GuestsPage from "./pages/GuestsPage";
import BookingsPage from "./pages/BookingsPage";
import SqlQueriesPage from "./pages/SqlQueriesPage";
import DbExplorerPage from "./pages/DbExplorerPage";

const PAGE_TITLES = {
  dashboard: "Live Dashboard",
  hotels: "Hotel Management",
  rooms: "Room Management",
  guests: "Guest Management",
  bookings: "Bookings & Reservations",
  sql: "SQL Query Console (Queries 1–10)",
  explorer: "Database Explorer & Backup",
};

export default function App({ initialPage = "dashboard" }) {
  const [activePage, setActivePage] = useState(initialPage);
  const [dbStatus, setDbStatus] = useState({ ok: false, database: "", dialect: "sqlite" });
  const [toasts, setToasts] = useState([]);
  const [refreshSignal, setRefreshSignal] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const pageRefreshRef = useRef(null);

  const notify = useCallback((message, type = "success") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setDbStatus({
        ok: h.status === "ok",
        database: h.database || "",
        dialect: h.dialect || "sqlite",
      });
    } catch {
      setDbStatus({ ok: false, database: "", dialect: "" });
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const handleDataChanged = useCallback(() => {
    setRefreshSignal((s) => s + 1);
    checkHealth();
  }, [checkHealth]);

  const registerRefresh = useCallback((fn) => {
    pageRefreshRef.current = fn;
  }, []);

  const handleManualRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await checkHealth();
      if (pageRefreshRef.current) {
        await pageRefreshRef.current();
      }
    } finally {
      setRefreshing(false);
    }
  }, [checkHealth]);

  return (
    <>
      <ToastList toasts={toasts} onDismiss={dismissToast} />
      <Layout
        activePage={activePage}
        onNavigate={setActivePage}
        dbStatus={dbStatus}
        pageTitle={PAGE_TITLES[activePage]}
        onRefresh={handleManualRefresh}
        refreshing={refreshing}
      >
        {activePage === "dashboard" && (
          <DashboardPage
            refreshSignal={refreshSignal}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "hotels" && (
          <HotelsPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "rooms" && (
          <RoomsPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "guests" && (
          <GuestsPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "bookings" && (
          <BookingsPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "sql" && (
          <SqlQueriesPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
        {activePage === "explorer" && (
          <DbExplorerPage
            notify={notify}
            onDataChanged={handleDataChanged}
            onRegisterRefresh={registerRefresh}
          />
        )}
      </Layout>
    </>
  );
}
