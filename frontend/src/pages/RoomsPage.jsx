import React, { useCallback, useEffect, useState } from "react";
import { Plus, Pencil, Trash2, Eye, IndianRupee } from "lucide-react";
import { api } from "../api/client";
import Modal from "../components/Modal";
import ConfirmDialog from "../components/ConfirmDialog";

const ROOM_TYPES = ["Standard", "Deluxe", "Suite", "Executive", "Penthouse"];

const EMPTY_FORM = {
  hotel_id: "",
  room_number: "",
  room_type: "Standard",
  price: "",
  capacity: "2",
  floor: "1",
  amenities: "",
  status: "Active",
};

export default function RoomsPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [rooms, setRooms] = useState([]);
  const [hotels, setHotels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [hotelFilter, setHotelFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [sortBy, setSortBy] = useState("room_id");
  const [checkIn, setCheckIn] = useState("");
  const [checkOut, setCheckOut] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingRoom, setEditingRoom] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [saving, setSaving] = useState(false);

  const [priceModalRoom, setPriceModalRoom] = useState(null);
  const [newPrice, setNewPrice] = useState("");
  const [priceError, setPriceError] = useState("");

  const [detailData, setDetailData] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = {
        search,
        hotel_id: hotelFilter,
        room_type: typeFilter,
        min_price: minPrice,
        max_price: maxPrice,
        sort_by: sortBy,
      };
      if (checkIn && checkOut) {
        params.check_in = checkIn;
        params.check_out = checkOut;
      }
      const [roomRows, hotelRows] = await Promise.all([api.getRooms(params), api.getHotels()]);
      setRooms(roomRows);
      setHotels(hotelRows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, hotelFilter, typeFilter, minPrice, maxPrice, sortBy, checkIn, checkOut]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  function openAdd() {
    setEditingRoom(null);
    setForm({
      ...EMPTY_FORM,
      hotel_id: hotels[0] ? String(hotels[0].hotel_id) : "",
    });
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function openEdit(room) {
    setEditingRoom(room);
    setForm({
      hotel_id: String(room.hotel_id),
      room_number: room.room_number,
      room_type: room.room_type,
      price: String(room.price),
      capacity: String(room.capacity),
      floor: String(room.floor),
      amenities: room.amenities || "",
      status: room.status,
    });
    setFormErrors({});
    setSubmitError("");
    setFormOpen(true);
  }

  function validate() {
    const errs = {};
    if (!form.hotel_id) errs.hotel_id = "Hotel is required";
    if (!form.room_number.trim()) errs.room_number = "Room number is required";
    const p = Number(form.price);
    if (!form.price || Number.isNaN(p) || p <= 0) errs.price = "Price must be greater than 0";
    const cap = Number(form.capacity);
    if (!Number.isInteger(cap) || cap < 1) errs.capacity = "Capacity must be at least 1";
    const fl = Number(form.floor);
    if (!Number.isInteger(fl) || fl < 0) errs.floor = "Floor must be 0 or higher";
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
        hotel_id: Number(form.hotel_id),
        room_number: form.room_number.trim(),
        room_type: form.room_type,
        price: Number(form.price),
        capacity: Number(form.capacity),
        floor: Number(form.floor),
        amenities: form.amenities.trim(),
        status: form.status,
      };
      if (editingRoom) {
        await api.updateRoom(editingRoom.room_id, payload);
        notify("Room updated in SQLite database.", "success");
      } else {
        await api.createRoom(payload);
        notify("Room created in SQLite database.", "success");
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

  async function handlePriceSave(e) {
    e.preventDefault();
    setPriceError("");
    const val = Number(newPrice);
    if (!newPrice || Number.isNaN(val) || val <= 0) {
      setPriceError("Price must be a positive number");
      return;
    }
    setSaving(true);
    try {
      await api.updateRoomPrice(priceModalRoom.room_id, val);
      notify(`Updated Room ${priceModalRoom.room_number} price to ₹${val.toFixed(2)}.`, "success");
      setPriceModalRoom(null);
      await load();
      onDataChanged?.();
    } catch (err) {
      setPriceError(err.message);
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleViewDetails(roomId) {
    try {
      const res = await api.getRoomDetails(roomId);
      setDetailData(res);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteRoom(deleteTarget.room_id);
      notify(`Room ${deleteTarget.room_number} deleted.`, "success");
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

  const datesActive = Boolean(checkIn && checkOut);

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Room Inventory & Date Availability</h2>
          <button type="button" className="btn btn-primary" onClick={openAdd}>
            <Plus size={16} />
            <span>Add Room</span>
          </button>
        </div>

        <div className="toolbar">
          <div className="field">
            <label htmlFor="room-search">Search Room # / Amenities</label>
            <input
              id="room-search"
              type="text"
              placeholder="e.g. 202 or Sea View"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="room-hotel-filter">Hotel</label>
            <select
              id="room-hotel-filter"
              value={hotelFilter}
              onChange={(e) => setHotelFilter(e.target.value)}
            >
              <option value="">All Hotels</option>
              {hotels.map((h) => (
                <option key={h.hotel_id} value={h.hotel_id}>
                  {h.name}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="room-type-filter">Room Type</label>
            <select
              id="room-type-filter"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="">All Types</option>
              {ROOM_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <div className="field" style={{ minWidth: 110 }}>
            <label htmlFor="min-price">Min Price</label>
            <input
              id="min-price"
              type="number"
              min="0"
              placeholder="0"
              value={minPrice}
              onChange={(e) => setMinPrice(e.target.value)}
            />
          </div>
          <div className="field" style={{ minWidth: 110 }}>
            <label htmlFor="max-price">Max Price</label>
            <input
              id="max-price"
              type="number"
              min="0"
              placeholder="50000"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="room-sort">Sort By</label>
            <select id="room-sort" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="room_id">Default (ID)</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="room_number">Room Number</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="avail-ci">Avail. Check-In</label>
            <input
              id="avail-ci"
              type="date"
              value={checkIn}
              onChange={(e) => setCheckIn(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="avail-co">Avail. Check-Out</label>
            <input
              id="avail-co"
              type="date"
              value={checkOut}
              onChange={(e) => setCheckOut(e.target.value)}
            />
          </div>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setSearch("");
              setHotelFilter("");
              setTypeFilter("");
              setMinPrice("");
              setMaxPrice("");
              setSortBy("room_id");
              setCheckIn("");
              setCheckOut("");
            }}
          >
            Clear
          </button>
        </div>

        {(checkIn && !checkOut) || (!checkIn && checkOut) ? (
          <div className="alert alert-warning">
            Select both Check-In and Check-Out dates to inspect live date-range availability.
          </div>
        ) : null}

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <div className="empty-state">Loading rooms...</div>
        ) : rooms.length === 0 ? (
          <div className="empty-state">No rooms match your filters.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Hotel</th>
                  <th>Room #</th>
                  <th>Type</th>
                  <th>Price / Night</th>
                  <th>Capacity</th>
                  <th>Status</th>
                  {datesActive && <th>Availability ({checkIn} → {checkOut})</th>}
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {rooms.map((r) => (
                  <tr key={r.room_id}>
                    <td>#{r.room_id}</td>
                    <td>{r.hotel_name}</td>
                    <td>
                      <strong>{r.room_number}</strong>
                    </td>
                    <td>{r.room_type}</td>
                    <td>
                      <strong>₹{r.price.toLocaleString()}</strong>
                    </td>
                    <td>{r.capacity} guests</td>
                    <td>
                      <span
                        className={`badge ${
                          r.status === "Active" ? "badge-success" : "badge-warning"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    {datesActive && (
                      <td>
                        <span
                          className={`badge ${
                            r.is_available_for_dates ? "badge-success" : "badge-danger"
                          }`}
                        >
                          {r.is_available_for_dates ? "Available" : "Occupied"}
                        </span>
                      </td>
                    )}
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleViewDetails(r.room_id)}
                      >
                        <Eye size={14} /> History
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => {
                          setPriceModalRoom(r);
                          setNewPrice(String(r.price));
                          setPriceError("");
                        }}
                      >
                        <IndianRupee size={14} /> Price
                      </button>
                      <button type="button" className="btn btn-sm" onClick={() => openEdit(r)}>
                        <Pencil size={14} /> Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() => setDeleteTarget(r)}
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
          title={editingRoom ? `Edit Room #${editingRoom.room_id}` : "Add New Room"}
          onClose={() => setFormOpen(false)}
        >
          <form onSubmit={handleSave} noValidate>
            {submitError && <div className="alert alert-error">{submitError}</div>}
            <div className="form-grid">
              <div className="field">
                <label htmlFor="r-hotel">Hotel *</label>
                <select
                  id="r-hotel"
                  value={form.hotel_id}
                  onChange={(e) => setForm({ ...form, hotel_id: e.target.value })}
                >
                  <option value="">Select Hotel</option>
                  {hotels.map((h) => (
                    <option key={h.hotel_id} value={h.hotel_id}>
                      {h.name} ({h.city})
                    </option>
                  ))}
                </select>
                {formErrors.hotel_id && <span className="field-error">{formErrors.hotel_id}</span>}
              </div>
              <div className="field">
                <label htmlFor="r-num">Room Number *</label>
                <input
                  id="r-num"
                  type="text"
                  value={form.room_number}
                  onChange={(e) => setForm({ ...form, room_number: e.target.value })}
                />
                {formErrors.room_number && (
                  <span className="field-error">{formErrors.room_number}</span>
                )}
              </div>
              <div className="field">
                <label htmlFor="r-type">Room Type *</label>
                <select
                  id="r-type"
                  value={form.room_type}
                  onChange={(e) => setForm({ ...form, room_type: e.target.value })}
                >
                  {ROOM_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="r-price">Nightly Price (₹) *</label>
                <input
                  id="r-price"
                  type="number"
                  step="0.01"
                  min="1"
                  value={form.price}
                  onChange={(e) => setForm({ ...form, price: e.target.value })}
                />
                {formErrors.price && <span className="field-error">{formErrors.price}</span>}
              </div>
              <div className="field">
                <label htmlFor="r-cap">Capacity *</label>
                <input
                  id="r-cap"
                  type="number"
                  min="1"
                  value={form.capacity}
                  onChange={(e) => setForm({ ...form, capacity: e.target.value })}
                />
                {formErrors.capacity && <span className="field-error">{formErrors.capacity}</span>}
              </div>
              <div className="field">
                <label htmlFor="r-floor">Floor *</label>
                <input
                  id="r-floor"
                  type="number"
                  min="0"
                  value={form.floor}
                  onChange={(e) => setForm({ ...form, floor: e.target.value })}
                />
                {formErrors.floor && <span className="field-error">{formErrors.floor}</span>}
              </div>
              <div className="field">
                <label htmlFor="r-status">Status *</label>
                <select
                  id="r-status"
                  value={form.status}
                  onChange={(e) => setForm({ ...form, status: e.target.value })}
                >
                  <option value="Active">Active</option>
                  <option value="Maintenance">Maintenance</option>
                </select>
              </div>
              <div className="field full">
                <label htmlFor="r-amenities">Amenities</label>
                <input
                  id="r-amenities"
                  type="text"
                  placeholder="Wi-Fi, AC, Sea View..."
                  value={form.amenities}
                  onChange={(e) => setForm({ ...form, amenities: e.target.value })}
                />
              </div>
            </div>
            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0, marginTop: 16 }}>
              <button type="button" className="btn" onClick={() => setFormOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving..." : editingRoom ? "Update Room" : "Save Room"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {priceModalRoom && (
        <Modal
          title={`Update Price — ${priceModalRoom.hotel_name} Room ${priceModalRoom.room_number}`}
          onClose={() => setPriceModalRoom(null)}
        >
          <form onSubmit={handlePriceSave} noValidate>
            {priceError && <div className="alert alert-error">{priceError}</div>}
            <div className="field">
              <label htmlFor="patch-price">New Nightly Price (₹) *</label>
              <input
                id="patch-price"
                type="number"
                step="0.01"
                value={newPrice}
                onChange={(e) => setNewPrice(e.target.value)}
              />
            </div>
            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0, marginTop: 16 }}>
              <button type="button" className="btn" onClick={() => setPriceModalRoom(null)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Updating..." : "Update Price"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {detailData && (
        <Modal
          title={`Room ${detailData.room.room_number} — ${detailData.room.hotel_name}`}
          onClose={() => setDetailData(null)}
          wide
        >
          <div className="summary-box">
            <span>
              <strong>Type:</strong> {detailData.room.room_type}
            </span>
            <span>
              <strong>Price:</strong> ₹{detailData.room.price.toLocaleString()} / night
            </span>
            <span>
              <strong>Capacity:</strong> {detailData.room.capacity}
            </span>
            <span>
              <strong>Floor:</strong> {detailData.room.floor}
            </span>
            <span>
              <strong>Amenities:</strong> {detailData.room.amenities || "Standard"}
            </span>
          </div>
          <h3 style={{ fontSize: 15 }}>Booking History ({detailData.booking_history.length})</h3>
          {detailData.booking_history.length === 0 ? (
            <div className="empty-state">This room has never been booked.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Booking #</th>
                    <th>Guest</th>
                    <th>Check-In</th>
                    <th>Check-Out</th>
                    <th>Nights</th>
                    <th>Total</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {detailData.booking_history.map((b) => (
                    <tr key={b.booking_id}>
                      <td>#{b.booking_id}</td>
                      <td>{b.guest_name}</td>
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
          title="Delete Room"
          message={`Delete Room ${deleteTarget.room_number} (${deleteTarget.hotel_name})? Rooms with existing bookings cannot be deleted.`}
          confirmLabel="Delete Room"
          danger
          busy={deleting}
          onConfirm={handleDelete}
          onCancel={() => setDeleteTarget(null)}
        />
      )}
    </div>
  );
}
