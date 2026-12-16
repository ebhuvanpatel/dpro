const API_BASE = import.meta.env.VITE_API_BASE || "";

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((err) => {
        const loc = Array.isArray(err.loc) ? err.loc.filter((p) => p !== "body").join(".") : "";
        return loc ? `${loc}: ${err.msg}` : err.msg;
      })
      .join("; ");
  }
  if (typeof data.message === "string") return data.message;
  return fallback;
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(options.body instanceof ArrayBuffer || options.rawBinary
        ? {}
        : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let errBody = null;
    try {
      errBody = await res.json();
    } catch {
      errBody = null;
    }
    throw new Error(extractErrorMessage(errBody, `Request failed with status ${res.status}`));
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return res.json();
  }
  return res;
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "") {
      qs.set(k, String(v).trim());
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const api = {
  health: () => request("/api/health"),

  // Dashboard
  getDashboard: () => request("/api/dashboard"),

  // Hotels
  getHotels: (params) => request(`/api/hotels${buildQuery(params)}`),
  getHotelCities: () => request("/api/hotels/cities"),
  getHotelDetails: (id) => request(`/api/hotels/${id}`),
  createHotel: (data) => request("/api/hotels", { method: "POST", body: JSON.stringify(data) }),
  updateHotel: (id, data) => request(`/api/hotels/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteHotel: (id) => request(`/api/hotels/${id}`, { method: "DELETE" }),

  // Rooms
  getRooms: (params) => request(`/api/rooms${buildQuery(params)}`),
  getRoomDetails: (id) => request(`/api/rooms/${id}`),
  createRoom: (data) => request("/api/rooms", { method: "POST", body: JSON.stringify(data) }),
  updateRoom: (id, data) => request(`/api/rooms/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  updateRoomPrice: (id, price) =>
    request(`/api/rooms/${id}/price`, { method: "PATCH", body: JSON.stringify({ price }) }),
  deleteRoom: (id) => request(`/api/rooms/${id}`, { method: "DELETE" }),

  // Guests
  getGuests: (params) => request(`/api/guests${buildQuery(params)}`),
  getGuestDetails: (id) => request(`/api/guests/${id}`),
  createGuest: (data) => request("/api/guests", { method: "POST", body: JSON.stringify(data) }),
  updateGuest: (id, data) => request(`/api/guests/${id}`, { method: "PUT", body: JSON.stringify(data) }),
  deleteGuest: (id) => request(`/api/guests/${id}`, { method: "DELETE" }),

  // Bookings
  getBookings: (params) => request(`/api/bookings${buildQuery(params)}`),
  getBooking: (id) => request(`/api/bookings/${id}`),
  createBooking: (data) => request("/api/bookings", { method: "POST", body: JSON.stringify(data) }),
  cancelBooking: (id, reason = "") =>
    request(`/api/bookings/${id}/cancel`, { method: "POST", body: JSON.stringify({ reason }) }),
  exportBookingsCsvUrl: (params) => `${API_BASE}/api/bookings/export${buildQuery(params)}`,

  // SQL Queries
  getSqlQueries: () => request("/api/sql/queries"),
  executeSqlQuery: (id, confirmWrite = false) =>
    request(`/api/sql/execute/${id}`, {
      method: "POST",
      body: JSON.stringify({ confirm_write: confirmWrite }),
    }),

  // Explorer & Backup/Restore
  getSchema: () => request("/api/explorer/schema"),
  getTableRecords: (tableName, params) =>
    request(`/api/explorer/tables/${encodeURIComponent(tableName)}/records${buildQuery(params)}`),
  backupDbUrl: () => `${API_BASE}/api/explorer/backup`,
  restoreDb: async (file) => {
    const buffer = await file.arrayBuffer();
    return request("/api/explorer/restore", {
      method: "POST",
      body: buffer,
      rawBinary: true,
      headers: { "Content-Type": "application/octet-stream" },
    });
  },
};
