import React, { useCallback, useEffect, useState } from "react";
import { Play, Trash2, AlertTriangle } from "lucide-react";
import { api } from "../api/client";
import ConfirmDialog from "../components/ConfirmDialog";

export default function SqlQueriesPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [queries, setQueries] = useState([]);
  const [selectedId, setSelectedId] = useState(1);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [executing, setExecuting] = useState(false);
  const [confirmWriteOpen, setConfirmWriteOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const list = await api.getSqlQueries();
      setQueries(list);
      if (list.length > 0 && !list.some((q) => q.id === selectedId)) {
        setSelectedId(list[0].id);
      }
    } catch (err) {
      setError(err.message);
    }
  }, [selectedId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  const activeQuery = queries.find((q) => q.id === Number(selectedId)) || null;

  async function runQuery(confirmWrite = false) {
    if (!activeQuery) return;
    setExecuting(true);
    setError("");
    try {
      const res = await api.executeSqlQuery(activeQuery.id, confirmWrite);
      setResult(res);
      if (res.status === "error") {
        setError(res.error || "SQL execution failed");
        notify(res.error || "SQL execution failed", "error");
      } else {
        if (res.is_write) {
          notify(
            `Query #${res.query_id} committed: ${res.affected_rows} room record(s) updated by 5%.`,
            "success"
          );
          onDataChanged?.();
        } else {
          notify(
            `Query #${res.query_id} executed in ${res.execution_time_ms} ms (${res.row_count} rows).`,
            "success"
          );
        }
      }
    } catch (err) {
      setError(err.message);
      notify(err.message, "error");
    } finally {
      setExecuting(false);
      setConfirmWriteOpen(false);
    }
  }

  function handleExecuteClick() {
    if (!activeQuery) return;
    if (activeQuery.is_write) {
      setConfirmWriteOpen(true);
    } else {
      runQuery(false);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Allowlisted SQL Queries (1–10) — Live SQLite Execution</h2>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setResult(null);
                setError("");
              }}
              disabled={!result && !error}
            >
              <Trash2 size={15} />
              <span>Clear</span>
            </button>
            <button
              type="button"
              className={`btn ${activeQuery?.is_write ? "btn-danger" : "btn-primary"}`}
              onClick={handleExecuteClick}
              disabled={!activeQuery || executing}
            >
              <Play size={15} />
              <span>
                {executing
                  ? "Executing..."
                  : activeQuery?.is_write
                  ? "Execute SQL (5% Update)"
                  : "Execute SQL"}
              </span>
            </button>
          </div>
        </div>

        <div className="toolbar">
          <div className="field" style={{ flex: 1, minWidth: 300 }}>
            <label htmlFor="sql-query-select">Select Predefined Query</label>
            <select
              id="sql-query-select"
              value={selectedId}
              onChange={(e) => {
                setSelectedId(Number(e.target.value));
                setError("");
              }}
            >
              {queries.map((q) => (
                <option key={q.id} value={q.id}>
                  Q{q.id}: {q.title} {q.is_write ? "[WRITE]" : "[READ]"}
                </option>
              ))}
            </select>
          </div>
        </div>

        {activeQuery && (
          <div>
            <div style={{ marginBottom: 8, fontSize: 13.5, color: "var(--text-muted)" }}>
              <span className="badge badge-info" style={{ marginRight: 8 }}>
                {activeQuery.category}
              </span>
              {activeQuery.is_write && (
                <span className="badge badge-warning" style={{ marginRight: 8 }}>
                  Modifies Database
                </span>
              )}
              <span>{activeQuery.description}</span>
            </div>
            <pre className="sql-code" aria-label="SQL Statement">
              {activeQuery.sql}
            </pre>
          </div>
        )}
      </div>

      {error && (
        <div className="alert alert-error">
          <span>
            <strong>SQL Error:</strong> {error}
          </span>
        </div>
      )}

      {result && (
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">
              Execution Result — Q{result.query_id}: {result.title}
            </h2>
            <span
              className={`badge ${result.status === "success" ? "badge-success" : "badge-danger"}`}
            >
              {result.status.toUpperCase()}
            </span>
          </div>

          <div className="summary-box">
            <span>
              <strong>Status:</strong> {result.status}
            </span>
            <span>
              <strong>Rows Returned:</strong> {result.row_count}
            </span>
            {result.is_write && (
              <span>
                <strong>Rows Modified:</strong> {result.affected_rows}
              </span>
            )}
            <span>
              <strong>Execution Time:</strong> {result.execution_time_ms} ms
            </span>
            <span>
              <strong>Columns:</strong> {result.columns.length}
            </span>
          </div>

          {result.status === "error" && result.error && (
            <div className="alert alert-error">{result.error}</div>
          )}

          {result.status === "success" && result.rows.length === 0 ? (
            <div className="empty-state">
              Query executed successfully and returned <strong>0 rows</strong>. Columns:{" "}
              {result.columns.join(", ")}
            </div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {result.columns.map((col) => (
                      <th key={col}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((row, idx) => (
                    <tr key={idx}>
                      {result.columns.map((col) => (
                        <td key={col}>
                          {row[col] === null || row[col] === undefined ? "NULL" : String(row[col])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {confirmWriteOpen && activeQuery && (
        <ConfirmDialog
          title="Confirm 5% Room Price Update"
          message={
            <span>
              <AlertTriangle size={16} style={{ verticalAlign: "middle", marginRight: 6 }} />
              Query 10 will execute <code>UPDATE rooms SET price = ROUND(price * 1.05, 2)</code>{" "}
              against the live SQLite database and persist the 5% increase across all rooms. Proceed?
            </span>
          }
          confirmLabel="Confirm Update"
          danger
          busy={executing}
          onConfirm={() => runQuery(true)}
          onCancel={() => setConfirmWriteOpen(false)}
        />
      )}
    </div>
  );
}
