import React, { useCallback, useEffect, useRef, useState } from "react";
import { Download, Upload, RefreshCw, Key, Link2 } from "lucide-react";
import { api } from "../api/client";

export default function DbExplorerPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [schema, setSchema] = useState(null);
  const [selectedTable, setSelectedTable] = useState("hotels");
  const [records, setRecords] = useState(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loadingSchema, setLoadingSchema] = useState(true);
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [error, setError] = useState("");
  const [restoring, setRestoring] = useState(false);
  const fileInputRef = useRef(null);

  const loadSchema = useCallback(async () => {
    setLoadingSchema(true);
    setError("");
    try {
      const s = await api.getSchema();
      setSchema(s);
      if (s.tables.length > 0 && !s.tables.some((t) => t.name === selectedTable)) {
        setSelectedTable(s.tables[0].name);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSchema(false);
    }
  }, [selectedTable]);

  const loadRecords = useCallback(async () => {
    if (!selectedTable) return;
    setLoadingRecords(true);
    try {
      const rec = await api.getTableRecords(selectedTable, {
        search,
        page,
        page_size: pageSize,
      });
      setRecords(rec);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoadingRecords(false);
    }
  }, [selectedTable, search, page, pageSize, notify]);

  const refreshAll = useCallback(async () => {
    await loadSchema();
    await loadRecords();
  }, [loadSchema, loadRecords]);

  useEffect(() => {
    loadSchema();
  }, [loadSchema]);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => refreshAll);
  }, [onRegisterRefresh, refreshAll]);

  function handleDownloadBackup() {
    const link = document.createElement("a");
    link.href = api.backupDbUrl();
    link.download =
      schema?.dialect === "postgresql"
        ? "hotel_management_backup.json"
        : "hotel_management_backup.db";
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  async function handleRestoreFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setRestoring(true);
    try {
      await api.restoreDb(file);
      notify("SQLite database backup validated and restored.", "success");
      await refreshAll();
      onDataChanged?.();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setRestoring(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  const activeTableMeta = schema?.tables.find((t) => t.name === selectedTable) || null;

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">SQLite Backup & Restore</h2>
            {schema?.database_path && (
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 4 }}>
                Persistent DB File: <code>{schema.database_path}</code>
              </div>
            )}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="btn" onClick={handleDownloadBackup}>
              <Download size={15} />
              <span>
                {schema?.dialect === "postgresql"
                  ? "Backup / Export (.json)"
                  : "Backup / Export (.db)"}
              </span>
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".db,.sqlite,.sqlite3,.json"
              style={{ display: "none" }}
              onChange={handleRestoreFile}
              aria-label="Restore database backup file"
            />
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => fileInputRef.current?.click()}
              disabled={restoring}
            >
              <Upload size={15} />
              <span>
                {restoring
                  ? "Validating & Restoring..."
                  : schema?.dialect === "postgresql"
                  ? "Restore (.json)"
                  : "Restore (.db / .json)"}
              </span>
            </button>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Live Schema & Table Inspector</h2>
          <button type="button" className="btn btn-sm" onClick={refreshAll}>
            <RefreshCw size={14} /> Refresh Records
          </button>
        </div>

        {loadingSchema && !schema ? (
          <div className="empty-state">Inspecting SQLite schema...</div>
        ) : (
          <>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
              {schema?.tables.map((t) => (
                <button
                  key={t.name}
                  type="button"
                  className={`btn ${selectedTable === t.name ? "btn-primary" : ""}`}
                  onClick={() => {
                    setSelectedTable(t.name);
                    setPage(1);
                    setSearch("");
                  }}
                >
                  <span>{t.name}</span>
                  <span
                    className="badge"
                    style={{
                      background: selectedTable === t.name ? "rgba(255,255,255,0.2)" : "#e2e8f0",
                      color: selectedTable === t.name ? "#fff" : "#334155",
                    }}
                  >
                    {t.row_count}
                  </span>
                </button>
              ))}
            </div>

            {activeTableMeta && (
              <div style={{ marginBottom: 18 }}>
                <h3 style={{ fontSize: 14.5, marginBottom: 8 }}>
                  Columns & Constraints for <code>{activeTableMeta.name}</code>
                </h3>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Column</th>
                        <th>Data Type</th>
                        <th>Nullable</th>
                        <th>Primary Key</th>
                        <th>Foreign Key Reference</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeTableMeta.columns.map((c) => (
                        <tr key={c.name}>
                          <td>
                            <strong>{c.name}</strong>
                          </td>
                          <td>
                            <code>{c.type}</code>
                          </td>
                          <td>{c.notnull ? "NOT NULL" : "NULL"}</td>
                          <td>
                            {c.is_primary_key ? (
                              <span className="badge badge-info">
                                <Key size={11} style={{ marginRight: 4 }} /> PK
                              </span>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td>
                            {c.foreign_key ? (
                              <span className="badge badge-warning">
                                <Link2 size={11} style={{ marginRight: 4 }} />
                                {c.foreign_key.target_table}.{c.foreign_key.target_column} (ON DELETE{" "}
                                {c.foreign_key.on_delete})
                              </span>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="toolbar">
              <div className="field" style={{ flex: 1, minWidth: 220 }}>
                <label htmlFor="exp-search">Search Records in {selectedTable}</label>
                <input
                  id="exp-search"
                  type="text"
                  placeholder="Search across all columns..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="field" style={{ minWidth: 110 }}>
                <label htmlFor="exp-size">Page Size</label>
                <select
                  id="exp-size"
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setPage(1);
                  }}
                >
                  <option value={5}>5 rows</option>
                  <option value={10}>10 rows</option>
                  <option value={25}>25 rows</option>
                  <option value={50}>50 rows</option>
                </select>
              </div>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setSearch("");
                  setPage(1);
                }}
              >
                Clear
              </button>
            </div>

            {loadingRecords && !records ? (
              <div className="empty-state">Loading records...</div>
            ) : records && records.rows.length === 0 ? (
              <div className="empty-state">No records found in {selectedTable}.</div>
            ) : records ? (
              <>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        {records.columns.map((c) => (
                          <th key={c}>{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {records.rows.map((r, idx) => (
                        <tr key={idx}>
                          {records.columns.map((c) => (
                            <td key={c}>
                              {r[c] === null || r[c] === undefined ? "NULL" : String(r[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginTop: 12,
                    fontSize: 13,
                  }}
                >
                  <span>
                    Showing page {records.page} of {records.total_pages} ({records.total_rows} total
                    records)
                  </span>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={records.page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={records.page >= records.total_pages}
                      onClick={() => setPage((p) => Math.min(records.total_pages, p + 1))}
                    >
                      Next
                    </button>
                  </div>
                </div>
              </>
            ) : null}
          </>
        )}
      </div>

      {schema && (
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Live Entity-Relationship (ER) Diagram</h2>
          </div>
          <div className="er-canvas">
            {schema.tables
              .filter((t) => t.name !== "system_meta")
              .map((t) => (
                <div key={t.name} className="er-table-box">
                  <div className="er-table-title">
                    <span>{t.name}</span>
                    <span>{t.row_count} rows</span>
                  </div>
                  {t.columns.map((col) => (
                    <div key={col.name} className="er-col">
                      <span>
                        {col.is_primary_key ? "🔑 " : col.foreign_key ? "🔗 " : ""}
                        {col.name}
                      </span>
                      <span style={{ color: "var(--text-muted)" }}>{col.type}</span>
                    </div>
                  ))}
                </div>
              ))}
          </div>
          <div style={{ marginTop: 14 }}>
            <h3 style={{ fontSize: 14, marginBottom: 6 }}>
              Foreign Key Relationships ({schema.relationships.length})
            </h3>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {schema.relationships.map((rel, i) => (
                <li key={i}>
                  <code>
                    {rel.from_table}.{rel.from_column}
                  </code>{" "}
                  →{" "}
                  <code>
                    {rel.to_table}.{rel.to_column}
                  </code>{" "}
                  (ON DELETE {rel.on_delete})
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
