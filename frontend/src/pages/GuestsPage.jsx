import React, { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, Trash2, Eye } from "lucide-react";
import { api } from "../api/client";
import Modal from "../components/Modal";
import ConfirmDialog from "../components/ConfirmDialog";

const EMPTY_FORM = {
  first_name: "",
  last_name: "",
  email: "",
  phone: "",
  id_proof_number: "",
  nationality: "",
};

export default function GuestsPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [guests, setGuests] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingGuest, setEditingGuest] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [saving, setSaving] = useState(false);

  const [detailData, setDetailData] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await api.getGuests({ search });
      setGuests(rows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  function openAdd() {
    setEditingGuest(null);
    setForm(EMPTY_FORM);
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function openEdit(g) {
    setEditingGuest(g);
    setForm({
      first_name: g.first_name,
      last_name: g.last_name,
      email: g.email,
      phone: g.phone,
      id_proof_number: g.id_proof_number || "",
      nationality: g.nationality || "",
    });
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function validate() {
    const errs = {};
    if (!form.first_name.trim()) errs.first_name = "First name is required";
    if (!form.last_name.trim()) errs.last_name = "Last name is required";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) {
      errs.email = "Valid email is required";
    }
    if (!form.phone.trim()) errs.phone = "Phone is required";
    setFormErrors(errs);
    return Object.keys(errs).length === 0;
  }

  async function handleSave(e) {
    e.preventDefault();
    setSubmitError("");
    if (!validate()) return;

    setSaving(true);
    try {
      const payload = {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        id_proof_number: form.id_proof_number.trim(),
        nationality: form.nationality.trim(),
      };
      if (editingGuest) {
        await api.updateGuest(editingGuest.guest_id, payload);
        notify("Guest updated in SQLite database.", "success");
      } else {
        await api.createGuest(payload);
        notify("Guest saved to SQLite database.", "success");
      }
      setFormOpen(false);
      await load();
      onDataChanged?.();
    } catch (err) {
      setSubmitError(err.message);
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleViewDetails(guestId) {
    try {
      const res = await api.getGuestDetails(guestId);
      setDetailData(res);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteGuest(deleteTarget.guest_id);
      notify(`Guest "${deleteTarget.first_name} ${deleteTarget.last_name}" deleted.`, "success");
      setDeleteTarget(null);
      await load();
      onDataChanged?.();
    } catch (err) {
      notify(err.message, "error");
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Guest Registry</h2>
          <button type="button" className="btn btn-primary" onClick={openAdd}>
            <Plus size={16} />
            <span>Add Guest</span>
          </button>
        </div>

        <div className="toolbar">
          <div className="field" style={{ flex: 1, minWidth: 240 }}>
            <label htmlFor="guest-search">Search Guests</label>
            <input
              id="guest-search"
              type="text"
              placeholder="Search by name, email, phone, or nationality..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <button type="button" className="btn" onClick={() => setSearch("")}>
            Clear
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <div className="empty-state">Loading guests...</div>
        ) : guests.length === 0 ? (
          <div className="empty-state">No guests found.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Phone</th>
                  <th>Nationality</th>
                  <th>Bookings (Active / Total)</th>
                  <th>Total Spent</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {guests.map((g) => (
                  <tr key={g.guest_id}>
                    <td>#{g.guest_id}</td>
                    <td>
                      <strong>
                        {g.first_name} {g.last_name}
                      </strong>
                    </td>
                    <td>{g.email}</td>
                    <td>{g.phone}</td>
                    <td>{g.nationality || "—"}</td>
                    <td>
                      {g.active_bookings} / {g.total_bookings}
                    </td>
                    <td>₹{g.total_spent.toLocaleString()}</td>
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleViewDetails(g.guest_id)}
                      >
                        <Eye size={14} /> Details
                      </button>
                      <button type="button" className="btn btn-sm" onClick={() => openEdit(g)}>
                        <Pencil size={14} /> Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() => setDeleteTarget(g)}
                      >
                        <Trash2 size={14} /> Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {formOpen && (
        <Modal
          title={editingGuest ? `Edit Guest #${editingGuest.guest_id}` : "Add New Guest"}
          onClose={() => setFormOpen(false)}
        >
          <form onSubmit={handleSave} noValidate>
            {submitError && <div className="alert alert-error">{submitError}</div>}
            <div className="form-grid">
              <div className="field">
                <label htmlFor="g-first">First Name *</label>
                <input
                  id="g-first"
                  type="text"
                  value={form.first_name}
                  onChange={(e) => setForm({ ...form, first_name: e.target.value })}
                />
                {formErrors.first_name && (
                  <span className="field-error">{formErrors.first_name}</span>
                )}
              </div>
              <div className="field">
                <label htmlFor="g-last">Last Name *</label>
                <input
                  id="g-last"
                  type="text"
                  value={form.last_name}
                  onChange={(e) => setForm({ ...form, last_name: e.target.value })}
                />
                {formErrors.last_name && (
                  <span className="field-error">{formErrors.last_name}</span>
                )}
              </div>
              <div className="field">
                <label htmlFor="g-email">Email *</label>
                <input
                  id="g-email"
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
                {formErrors.email && <span className="field-error">{formErrors.email}</span>}
              </div>
              <div className="field">
                <label htmlFor="g-phone">Phone *</label>
                <input
                  id="g-phone"
                  type="text"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
                {formErrors.phone && <span className="field-error">{formErrors.phone}</span>}
              </div>
              <div className="field">
                <label htmlFor="g-id">ID Proof Number</label>
                <input
                  id="g-id"
                  type="text"
                  value={form.id_proof_number}
                  onChange={(e) => setForm({ ...form, id_proof_number: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="g-nat">Nationality</label>
                <input
                  id="g-nat"
                  type="text"
                  value={form.nationality}
                  onChange={(e) => setForm({ ...form, nationality: e.target.value })}
                />
              </div>
            </div>
            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0, marginTop: 16 }}>
              <button type="button" className="btn" onClick={() => setFormOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving..." : editingGuest ? "Update Guest" : "Save Guest"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {detailData && (
        <Modal
          title={`Guest Profile — ${detailData.guest.first_name} ${detailData.guest.last_name}`}
          onClose={() => setDetailData(null)}
          wide
        >
          <div className="summary-box">
            <span>
              <strong>Email:</strong> {detailData.guest.email}
            </span>
            <span>
              <strong>Phone:</strong> {detailData.guest.phone}
            </span>
            <span>
              <strong>ID Proof:</strong> {detailData.guest.id_proof_number || "N/A"}
            </span>
            <span>
              <strong>Nationality:</strong> {detailData.guest.nationality || "N/A"}
            </span>
            <span>
              <strong>Total Spent:</strong> ₹{detailData.guest.total_spent.toLocaleString()}
            </span>
          </div>

          <h3 style={{ fontSize: 15 }}>Booking History ({detailData.bookings.length})</h3>
          {detailData.bookings.length === 0 ? (
            <div className="empty-state">No bookings found for this guest.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Booking #</th>
                    <th>Hotel</th>
                    <th>Room</th>
                    <th>Check-In</th>
                    <th>Check-Out</th>
                    <th>Nights</th>
                    <th>Amount</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {detailData.bookings.map((b) => (
                    <tr key={b.booking_id}>
                      <td>#{b.booking_id}</td>
                      <td>{b.hotel_name}</td>
                      <td>
                        {b.room_number} ({b.room_type})
                      </td>
                      <td>{b.check_in_date}</td>
                      <td>{b.check_out_date}</td>
                      <td>{b.nights}</td>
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
        </Modal>
      )}

      {deleteTarget && (
        <ConfirmDialog
          title="Delete Guest"
          message={`Delete guest "${deleteTarget.first_name} ${deleteTarget.last_name}"? Guests with existing bookings cannot be deleted.`}
          confirmLabel="Delete Guest"
          danger
          busy={deleting}
          onConfirm={handleDelete}
          onCancel={() => setDeleteTarget(null)}
        />
      )}
    </div>
  );
}
