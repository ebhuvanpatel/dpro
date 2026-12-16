import React, { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, Trash2, Eye } from "lucide-react";
import { api } from "../api/client";
import Modal from "../components/Modal";
import ConfirmDialog from "../components/ConfirmDialog";

const EMPTY_FORM = {
  hotel_id: "",
  name: "",
  city: "",
  address: "",
  rating: "4.5",
  phone: "",
  email: "",
};

export default function HotelsPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [hotels, setHotels] = useState([]);
  const [cities, setCities] = useState([]);
  const [search, setSearch] = useState("");
  const [cityFilter, setCityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingHotel, setEditingHotel] = useState(null);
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
      const [rows, cityList] = await Promise.all([
        api.getHotels({ search, city: cityFilter }),
        api.getHotelCities(),
      ]);
      setHotels(rows);
      setCities(cityList);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, cityFilter]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  function openAdd() {
    setEditingHotel(null);
    setForm(EMPTY_FORM);
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function openEdit(hotel) {
    setEditingHotel(hotel);
    setForm({
      hotel_id: String(hotel.hotel_id),
      name: hotel.name,
      city: hotel.city,
      address: hotel.address,
      rating: String(hotel.rating),
      phone: hotel.phone,
      email: hotel.email,
    });
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function validate() {
    const errs = {};
    if (!form.name.trim()) errs.name = "Hotel name is required";
    if (!form.city.trim()) errs.city = "City is required";
    if (!form.address.trim()) errs.address = "Address is required";
    const r = Number(form.rating);
    if (Number.isNaN(r) || r < 1 || r > 5) errs.rating = "Rating must be between 1.0 and 5.0";
    if (!form.phone.trim()) errs.phone = "Phone is required";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) {
      errs.email = "Valid email is required";
    }
    if (!editingHotel && form.hotel_id.trim() !== "") {
      const idNum = Number(form.hotel_id);
      if (!Number.isInteger(idNum) || idNum < 1) {
        errs.hotel_id = "Optional Hotel ID must be a positive integer";
      }
    }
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
        name: form.name.trim(),
        city: form.city.trim(),
        address: form.address.trim(),
        rating: Number(form.rating),
        phone: form.phone.trim(),
        email: form.email.trim(),
      };
      if (editingHotel) {
        await api.updateHotel(editingHotel.hotel_id, payload);
        notify("Hotel updated in SQLite database.", "success");
      } else {
        if (form.hotel_id.trim() !== "") {
          payload.hotel_id = Number(form.hotel_id.trim());
        }
        await api.createHotel(payload);
        notify("Hotel saved to SQLite database.", "success");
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

  async function handleViewDetails(hotelId) {
    try {
      const details = await api.getHotelDetails(hotelId);
      setDetailData(details);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteHotel(deleteTarget.hotel_id);
      notify(`Hotel "${deleteTarget.name}" deleted.`, "success");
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
          <h2 className="card-title">Hotel Directory</h2>
          <button type="button" className="btn btn-primary" onClick={openAdd}>
            <Plus size={16} />
            <span>Add Hotel</span>
          </button>
        </div>

        <div className="toolbar">
          <div className="field" style={{ flex: 1, minWidth: 220 }}>
            <label htmlFor="hotel-search">Search Hotels</label>
            <input
              id="hotel-search"
              type="text"
              placeholder="Search by hotel name, city, or address..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="hotel-city-filter">Filter by City</label>
            <select
              id="hotel-city-filter"
              value={cityFilter}
              onChange={(e) => setCityFilter(e.target.value)}
            >
              <option value="">All Cities</option>
              {cities.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setSearch("");
              setCityFilter("");
            }}
          >
            Clear
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <div className="empty-state">Loading hotels...</div>
        ) : hotels.length === 0 ? (
          <div className="empty-state">No hotels match your criteria.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Name</th>
                  <th>City</th>
                  <th>Rating</th>
                  <th>Rooms</th>
                  <th>Active Bookings</th>
                  <th>Revenue</th>
                  <th>Phone</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {hotels.map((h) => (
                  <tr key={h.hotel_id}>
                    <td>#{h.hotel_id}</td>
                    <td>
                      <strong>{h.name}</strong>
                    </td>
                    <td>{h.city}</td>
                    <td>{h.rating.toFixed(1)} ★</td>
                    <td>{h.room_count}</td>
                    <td>{h.active_bookings_count}</td>
                    <td>₹{h.total_revenue.toLocaleString()}</td>
                    <td>{h.phone}</td>
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleViewDetails(h.hotel_id)}
                        title="View Hotel Details"
                      >
                        <Eye size={14} /> Details
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => openEdit(h)}
                        title="Edit Hotel"
                      >
                        <Pencil size={14} /> Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() => setDeleteTarget(h)}
                        title="Delete Hotel"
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
          title={editingHotel ? `Edit Hotel #${editingHotel.hotel_id}` : "Add New Hotel"}
          onClose={() => setFormOpen(false)}
        >
          <form onSubmit={handleSave} noValidate>
            {submitError && <div className="alert alert-error">{submitError}</div>}
            <div className="form-grid">
              {!editingHotel && (
                <div className="field">
                  <label htmlFor="h-id">Hotel ID (Optional PK)</label>
                  <input
                    id="h-id"
                    type="number"
                    min="1"
                    placeholder="Auto-generated if blank"
                    value={form.hotel_id}
                    onChange={(e) => setForm({ ...form, hotel_id: e.target.value })}
                  />
                  {formErrors.hotel_id && <span className="field-error">{formErrors.hotel_id}</span>}
                </div>
              )}
              <div className="field">
                <label htmlFor="h-name">Hotel Name *</label>
                <input
                  id="h-name"
                  type="text"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
                {formErrors.name && <span className="field-error">{formErrors.name}</span>}
              </div>
              <div className="field">
                <label htmlFor="h-city">City *</label>
                <input
                  id="h-city"
                  type="text"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                />
                {formErrors.city && <span className="field-error">{formErrors.city}</span>}
              </div>
              <div className="field">
                <label htmlFor="h-rating">Rating (1.0 - 5.0) *</label>
                <input
                  id="h-rating"
                  type="number"
                  step="0.1"
                  min="1"
                  max="5"
                  value={form.rating}
                  onChange={(e) => setForm({ ...form, rating: e.target.value })}
                />
                {formErrors.rating && <span className="field-error">{formErrors.rating}</span>}
              </div>
              <div className="field">
                <label htmlFor="h-phone">Phone *</label>
                <input
                  id="h-phone"
                  type="text"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
                {formErrors.phone && <span className="field-error">{formErrors.phone}</span>}
              </div>
              <div className="field">
                <label htmlFor="h-email">Email *</label>
                <input
                  id="h-email"
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
                {formErrors.email && <span className="field-error">{formErrors.email}</span>}
              </div>
              <div className="field full">
                <label htmlFor="h-address">Address *</label>
                <input
                  id="h-address"
                  type="text"
                  value={form.address}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                />
                {formErrors.address && <span className="field-error">{formErrors.address}</span>}
              </div>
            </div>
            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0, marginTop: 16 }}>
              <button type="button" className="btn" onClick={() => setFormOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving..." : editingHotel ? "Update Hotel" : "Save Hotel"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {detailData && (
        <Modal
          title={`Hotel Details — ${detailData.hotel.name}`}
          onClose={() => setDetailData(null)}
          wide
        >
          <div style={{ marginBottom: 14 }}>
            <p style={{ margin: "4px 0" }}>
              <strong>City:</strong> {detailData.hotel.city} · <strong>Address:</strong>{" "}
              {detailData.hotel.address}
            </p>
            <p style={{ margin: "4px 0" }}>
              <strong>Rating:</strong> {detailData.hotel.rating.toFixed(1)} ★ ·{" "}
              <strong>Phone:</strong> {detailData.hotel.phone} · <strong>Email:</strong>{" "}
              {detailData.hotel.email}
            </p>
          </div>
          <div className="summary-box">
            <span>
              <strong>Total Rooms:</strong> {detailData.statistics.total_rooms}
            </span>
            <span>
              <strong>Occupied Today:</strong> {detailData.statistics.occupied_today}
            </span>
            <span>
              <strong>Active Bookings:</strong> {detailData.statistics.active_bookings}
            </span>
            <span>
              <strong>Cancelled Bookings:</strong> {detailData.statistics.cancelled_bookings}
            </span>
            <span>
              <strong>Total Revenue:</strong> ₹{detailData.statistics.total_revenue.toLocaleString()}
            </span>
          </div>

          <h3 style={{ fontSize: 15, marginTop: 16 }}>Associated Rooms</h3>
          {detailData.rooms.length === 0 ? (
            <div className="empty-state">No rooms added for this hotel yet.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Room #</th>
                    <th>Type</th>
                    <th>Price / Night</th>
                    <th>Capacity</th>
                    <th>Floor</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {detailData.rooms.map((r) => (
                    <tr key={r.room_id}>
                      <td>{r.room_number}</td>
                      <td>{r.room_type}</td>
                      <td>₹{r.price.toLocaleString()}</td>
                      <td>{r.capacity}</td>
                      <td>{r.floor}</td>
                      <td>
                        <span
                          className={`badge ${
                            r.status === "Active" ? "badge-success" : "badge-warning"
                          }`}
                        >
                          {r.status}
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
          title="Delete Hotel"
          message={`Are you sure you want to delete "${deleteTarget.name}" (#${deleteTarget.hotel_id})? Hotels with existing rooms or bookings cannot be deleted.`}
          confirmLabel="Delete Hotel"
          danger
          busy={deleting}
          onConfirm={handleDelete}
          onCancel={() => setDeleteTarget(null)}
        />
      )}
    </div>
  );
}
