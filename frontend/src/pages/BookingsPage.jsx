import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Eye, XCircle, Download } from "lucide-react";
import { api } from "../api/client";
import Modal from "../components/Modal";

function todayIso(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return d.toISOString().slice(0, 10);
}

export default function BookingsPage({ notify, onDataChanged, onRegisterRefresh }) {
  const [bookings, setBookings] = useState([]);
  const [hotels, setHotels] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [guests, setGuests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [hotelFilter, setHotelFilter] = useState("");
  const [guestFilter, setGuestFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    hotel_id: "",
    room_id: "",
    guest_id: "",
    check_in_date: todayIso(0),
    check_out_date: todayIso(2),
    notes: "",
  });
  const [formErrors, setFormErrors] = useState({});
  const [submitError, setSubmitError] = useState("");
  const [saving, setSaving] = useState(false);

  const [detailBooking, setDetailBooking] = useState(null);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelling, setCancelling] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [bRows, hRows, rRows, gRows] = await Promise.all([
        api.getBookings({
          search,
          hotel_id: hotelFilter,
          guest_id: guestFilter,
          status: statusFilter,
          from_date: fromDate,
          to_date: toDate,
        }),
        api.getHotels(),
        api.getRooms(),
        api.getGuests(),
      ]);
      setBookings(bRows);
      setHotels(hRows);
      setRooms(rRows);
      setGuests(gRows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, hotelFilter, guestFilter, statusFilter, fromDate, toDate]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (onRegisterRefresh) onRegisterRefresh(() => load);
  }, [onRegisterRefresh, load]);

  const roomsForSelectedHotel = useMemo(() => {
    if (!form.hotel_id) return [];
    return rooms.filter((r) => String(r.hotel_id) === String(form.hotel_id));
  }, [rooms, form.hotel_id]);

  const selectedRoomObj = useMemo(() => {
    return rooms.find((r) => String(r.room_id) === String(form.room_id)) || null;
  }, [rooms, form.room_id]);

  const computedStay = useMemo(() => {
    if (!form.check_in_date || !form.check_out_date) return { nights: 0, total: 0, valid: false };
    const d1 = new Date(`${form.check_in_date}T00:00:00Z`);
    const d2 = new Date(`${form.check_out_date}T00:00:00Z`);
    const diffDays = Math.round((d2 - d1) / (1000 * 60 * 60 * 24));
    if (Number.isNaN(diffDays) || diffDays <= 0) {
      return { nights: diffDays || 0, total: 0, valid: false };
    }
    const price = selectedRoomObj ? selectedRoomObj.price : 0;
    return {
      nights: diffDays,
      total: Number((diffDays * price).toFixed(2)),
      valid: true,
    };
  }, [form.check_in_date, form.check_out_date, selectedRoomObj]);

  function openNewBooking() {
    const firstHotelId = hotels[0] ? String(hotels[0].hotel_id) : "";
    const firstRoom = rooms.find((r) => String(r.hotel_id) === firstHotelId);
    setForm({
      hotel_id: firstHotelId,
      room_id: firstRoom ? String(firstRoom.room_id) : "",
      guest_id: guests[0] ? String(guests[0].guest_id) : "",
      check_in_date: todayIso(1),
      check_out_date: todayIso(3),
      notes: "",
    });
    setFormErrors({});
    setSubmitError("");
    setCreateOpen(true);
  }

  function handleHotelChange(newHotelId) {
    const firstRoom = rooms.find((r) => String(r.hotel_id) === String(newHotelId));
    setForm({
      ...form,
      hotel_id: newHotelId,
      room_id: firstRoom ? String(firstRoom.room_id) : "",
    });
  }

  function validateForm() {
    const errs = {};
    if (!form.hotel_id) errs.hotel_id = "Please select a hotel";
    if (!form.room_id) errs.room_id = "Please select a room";
    if (!form.guest_id) errs.guest_id = "Please select a guest";
    if (!form.check_in_date) errs.check_in_date = "Check-in date is required";
    if (!form.check_out_date) errs.check_out_date = "Check-out date is required";
    if (form.check_in_date && form.check_out_date && form.check_out_date <= form.check_in_date) {
      errs.check_out_date = "Check-out date must be strictly after check-in date";
    }
    setFormErrors(errs);
    return Object.keys(errs).length === 0;
  }

  async function handleCreateBooking(e) {
    e.preventDefault();
    setSubmitError("");
    if (!validateForm()) return;

    setSaving(true);
    try {
      const created = await api.createBooking({
        hotel_id: Number(form.hotel_id),
        room_id: Number(form.room_id),
        guest_id: Number(form.guest_id),
        check_in_date: form.check_in_date,
        check_out_date: form.check_out_date,
        notes: form.notes.trim(),
      });
      notify(
        `Booking #${created.booking_id} confirmed (${created.nights} nights · ₹${created.total_amount.toLocaleString()}).`,
        "success"
      );
      setCreateOpen(false);
      await load();
      onDataChanged?.();
    } catch (err) {
      setSubmitError(err.message);
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleCancelBooking(e) {
    e.preventDefault();
    if (!cancelTarget) return;
    setCancelling(true);
    try {
      await api.cancelBooking(cancelTarget.booking_id, cancelReason);
      notify(`Booking #${cancelTarget.booking_id} cancelled.`, "success");
      setCancelTarget(null);
      setCancelReason("");
      await load();
      onDataChanged?.();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setCancelling(false);
    }
  }

  function handleExportCsv() {
    const url = api.exportBookingsCsvUrl({
      search,
      hotel_id: hotelFilter,
      guest_id: guestFilter,
      status: statusFilter,
      from_date: fromDate,
      to_date: toDate,
    });
    const link = document.createElement("a");
    link.href = url;
    link.download = "bookings_export.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Reservations & Booking History</h2>
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="btn" onClick={handleExportCsv}>
              <Download size={15} />
              <span>Export CSV</span>
            </button>
            <button type="button" className="btn btn-primary" onClick={openNewBooking}>
              <Plus size={16} />
              <span>New Booking</span>
            </button>
          </div>
        </div>

        <div className="toolbar">
          <div className="field">
            <label htmlFor="b-search">Search</label>
            <input
              id="b-search"
              type="text"
              placeholder="Guest, hotel, or room #..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="b-hotel-filter">Hotel</label>
            <select
              id="b-hotel-filter"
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
            <label htmlFor="b-guest-filter">Guest</label>
            <select
              id="b-guest-filter"
              value={guestFilter}
              onChange={(e) => setGuestFilter(e.target.value)}
            >
              <option value="">All Guests</option>
              {guests.map((g) => (
                <option key={g.guest_id} value={g.guest_id}>
                  {g.first_name} {g.last_name}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="b-status-filter">Status</label>
            <select
              id="b-status-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="Confirmed">Confirmed</option>
              <option value="Cancelled">Cancelled</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="b-from">From Date</label>
            <input
              id="b-from"
              type="date"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="b-to">To Date</label>
            <input id="b-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
          </div>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setSearch("");
              setHotelFilter("");
              setGuestFilter("");
              setStatusFilter("");
              setFromDate("");
              setToDate("");
            }}
          >
            Clear
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <div className="empty-state">Loading bookings...</div>
        ) : bookings.length === 0 ? (
          <div className="empty-state">No bookings match your filters.</div>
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
                  <th>Nights</th>
                  <th>Total</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map((b) => (
                  <tr key={b.booking_id}>
                    <td>#{b.booking_id}</td>
                    <td>{b.hotel_name}</td>
                    <td>
                      {b.room_number} ({b.room_type})
                    </td>
                    <td>{b.guest_name}</td>
                    <td>{b.check_in_date}</td>
                    <td>{b.check_out_date}</td>
                    <td>{b.nights}</td>
                    <td>
                      <strong>₹{b.total_amount.toLocaleString()}</strong>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          b.status === "Cancelled" ? "badge-danger" : "badge-success"
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => setDetailBooking(b)}
                      >
                        <Eye size={14} /> Details
                      </button>
                      {b.status !== "Cancelled" && (
                        <button
                          type="button"
                          className="btn btn-sm btn-danger"
                          onClick={() => {
                            setCancelTarget(b);
                            setCancelReason("");
                          }}
                        >
                          <XCircle size={14} /> Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {createOpen && (
        <Modal title="Create New Booking" onClose={() => setCreateOpen(false)}>
          <form onSubmit={handleCreateBooking} noValidate>
            {submitError && <div className="alert alert-error">{submitError}</div>}
            <div className="form-grid">
              <div className="field">
                <label htmlFor="nb-hotel">Hotel *</label>
                <select
                  id="nb-hotel"
                  value={form.hotel_id}
                  onChange={(e) => handleHotelChange(e.target.value)}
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
                <label htmlFor="nb-room">Room *</label>
                <select
                  id="nb-room"
                  value={form.room_id}
                  onChange={(e) => setForm({ ...form, room_id: e.target.value })}
                >
                  <option value="">Select Room</option>
                  {roomsForSelectedHotel.map((r) => (
                    <option key={r.room_id} value={r.room_id}>
                      Room {r.room_number} — {r.room_type} (₹{r.price.toLocaleString()}/night) [{r.status}]
                    </option>
                  ))}
                </select>
                {formErrors.room_id && <span className="field-error">{formErrors.room_id}</span>}
              </div>
              <div className="field full">
                <label htmlFor="nb-guest">Guest *</label>
                <select
                  id="nb-guest"
                  value={form.guest_id}
                  onChange={(e) => setForm({ ...form, guest_id: e.target.value })}
                >
                  <option value="">Select Guest</option>
                  {guests.map((g) => (
                    <option key={g.guest_id} value={g.guest_id}>
                      {g.first_name} {g.last_name} ({g.email})
                    </option>
                  ))}
                </select>
                {formErrors.guest_id && <span className="field-error">{formErrors.guest_id}</span>}
              </div>
              <div className="field">
                <label htmlFor="nb-ci">Check-In Date (Inclusive) *</label>
                <input
                  id="nb-ci"
                  type="date"
                  value={form.check_in_date}
                  onChange={(e) => setForm({ ...form, check_in_date: e.target.value })}
                />
                {formErrors.check_in_date && (
                  <span className="field-error">{formErrors.check_in_date}</span>
                )}
              </div>
              <div className="field">
                <label htmlFor="nb-co">Check-Out Date (Exclusive) *</label>
                <input
                  id="nb-co"
                  type="date"
                  value={form.check_out_date}
                  onChange={(e) => setForm({ ...form, check_out_date: e.target.value })}
                />
                {formErrors.check_out_date && (
                  <span className="field-error">{formErrors.check_out_date}</span>
                )}
              </div>
              <div className="field full">
                <label htmlFor="nb-notes">Booking Notes</label>
                <input
                  id="nb-notes"
                  type="text"
                  placeholder="Optional requests..."
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                />
              </div>
            </div>

            <div className="summary-box">
              <span>
                <strong>Duration:</strong> {computedStay.valid ? `${computedStay.nights} night(s)` : "Invalid dates"}
              </span>
              <span>
                <strong>Rate:</strong>{" "}
                {selectedRoomObj ? `₹${selectedRoomObj.price.toLocaleString()} / night` : "—"}
              </span>
              <span>
                <strong>Estimated Total:</strong>{" "}
                {computedStay.valid ? `₹${computedStay.total.toLocaleString()}` : "—"}
              </span>
            </div>

            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0 }}>
              <button type="button" className="btn" onClick={() => setCreateOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Validating & Saving..." : "Confirm Booking"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {detailBooking && (
        <Modal title={`Booking #${detailBooking.booking_id}`} onClose={() => setDetailBooking(null)}>
          <div style={{ display: "grid", gap: 8, fontSize: 14 }}>
            <div>
              <strong>Hotel:</strong> {detailBooking.hotel_name}
            </div>
            <div>
              <strong>Room:</strong> {detailBooking.room_number} ({detailBooking.room_type} — ₹
              {detailBooking.room_price.toLocaleString()}/night)
            </div>
            <div>
              <strong>Guest:</strong> {detailBooking.guest_name} ({detailBooking.guest_email})
            </div>
            <div>
              <strong>Dates:</strong> {detailBooking.check_in_date} → {detailBooking.check_out_date}{" "}
              ({detailBooking.nights} nights)
            </div>
            <div>
              <strong>Total Amount:</strong> ₹{detailBooking.total_amount.toLocaleString()}
            </div>
            <div>
              <strong>Status:</strong> {detailBooking.status}
            </div>
            <div>
              <strong>Notes:</strong> {detailBooking.notes || "—"}
            </div>
            <div>
              <strong>Created:</strong> {detailBooking.created_at}
            </div>
            <div>
              <strong>Updated:</strong> {detailBooking.updated_at}
            </div>
          </div>
        </Modal>
      )}

      {cancelTarget && (
        <Modal
          title={`Cancel Booking #${cancelTarget.booking_id}`}
          onClose={() => setCancelTarget(null)}
        >
          <form onSubmit={handleCancelBooking}>
            <p style={{ marginTop: 0 }}>
              Cancel reservation for <strong>{cancelTarget.guest_name}</strong> at{" "}
              <strong>{cancelTarget.hotel_name}</strong> (Room {cancelTarget.room_number},{" "}
              {cancelTarget.check_in_date} to {cancelTarget.check_out_date})? Cancelled bookings no
              longer block room availability.
            </p>
            <div className="field">
              <label htmlFor="cancel-reason">Cancellation Reason (Optional)</label>
              <input
                id="cancel-reason"
                type="text"
                placeholder="e.g. Guest rescheduled"
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
              />
            </div>
            <div className="modal-footer" style={{ paddingLeft: 0, paddingRight: 0, marginTop: 16 }}>
              <button
                type="button"
                className="btn"
                onClick={() => setCancelTarget(null)}
                disabled={cancelling}
              >
                Keep Booking
              </button>
              <button type="submit" className="btn btn-danger" disabled={cancelling}>
                {cancelling ? "Cancelling..." : "Confirm Cancellation"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
