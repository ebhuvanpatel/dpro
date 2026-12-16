import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, describe, it, expect, beforeEach } from "vitest";
import App from "../App";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: {
    health: vi.fn(),
    getDashboard: vi.fn(),
    getHotels: vi.fn(),
    getHotelCities: vi.fn(),
    getHotelDetails: vi.fn(),
    createHotel: vi.fn(),
    updateHotel: vi.fn(),
    deleteHotel: vi.fn(),
    getRooms: vi.fn(),
    getRoomDetails: vi.fn(),
    createRoom: vi.fn(),
    updateRoom: vi.fn(),
    updateRoomPrice: vi.fn(),
    deleteRoom: vi.fn(),
    getGuests: vi.fn(),
    getGuestDetails: vi.fn(),
    createGuest: vi.fn(),
    updateGuest: vi.fn(),
    deleteGuest: vi.fn(),
    getBookings: vi.fn(),
    createBooking: vi.fn(),
    cancelBooking: vi.fn(),
    exportBookingsCsvUrl: vi.fn(() => "/api/bookings/export"),
    getSqlQueries: vi.fn(),
    executeSqlQuery: vi.fn(),
    getSchema: vi.fn(),
    getTableRecords: vi.fn(),
    backupDbUrl: vi.fn(() => "/api/explorer/backup"),
    restoreDb: vi.fn(),
  },
}));

describe("Navigation and Dashboard API Integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.health.mockResolvedValue({ status: "ok", database: "hotel_management.db" });
    api.getDashboard.mockResolvedValue({
      as_of_date: "2026-12-17",
      total_hotels: 4,
      total_rooms: 12,
      active_rooms_count: 12,
      maintenance_rooms_count: 0,
      total_guests: 5,
      total_bookings: 6,
      active_bookings: 5,
      cancelled_bookings: 1,
      currently_occupied_rooms: 3,
      available_rooms: 9,
      total_booking_revenue: 120000,
      revenue_by_hotel: [
        { hotel_id: 1, hotel_name: "Grand Horizon Palace", city: "Mumbai", active_bookings: 2, revenue: 71600 },
      ],
      rooms_by_type: [{ room_type: "Suite", count: 4, avg_price: 11700 }],
      bookings_by_status: [],
      recent_bookings: [],
    });
    api.getHotels.mockResolvedValue([
      {
        hotel_id: 1,
        name: "Grand Horizon Palace",
        city: "Mumbai",
        address: "14 Marine Drive",
        rating: 4.8,
        phone: "123456",
        email: "info@ghp.test",
        created_at: "2026-12-17T00:00:00Z",
        room_count: 4,
        active_bookings_count: 2,
        total_revenue: 71600,
      },
    ]);
    api.getHotelCities.mockResolvedValue(["Mumbai"]);
    api.getRooms.mockResolvedValue([]);
    api.getGuests.mockResolvedValue([]);
    api.getBookings.mockResolvedValue([]);
    api.getSqlQueries.mockResolvedValue([
      { id: 1, title: "Hotels Overview", description: "Join", category: "Joins", is_write: false, sql: "SELECT 1;" },
    ]);
    api.getSchema.mockResolvedValue({
      database_path: "hotel_management.db",
      tables: [
        {
          name: "hotels",
          row_count: 4,
          primary_keys: ["hotel_id"],
          columns: [{ cid: 0, name: "hotel_id", type: "INTEGER", notnull: true, is_primary_key: true, foreign_key: null }],
          foreign_keys: [],
        },
      ],
      relationships: [],
    });
    api.getTableRecords.mockResolvedValue({
      table_name: "hotels",
      columns: ["hotel_id"],
      rows: [{ hotel_id: 1 }],
      total_rows: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
  });

  it("loads live dashboard KPIs and navigates across all 7 sections", async () => {
    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText("Grand Horizon Palace")).toBeInTheDocument();
    expect(screen.getByText(`₹${(120000).toLocaleString()}`)).toBeInTheDocument();
    expect(screen.getByText(/SQLite Connected/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Hotels$/i }));
    expect(await screen.findByRole("heading", { name: /Hotel Directory/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Rooms$/i }));
    expect(await screen.findByRole("heading", { name: /Room Inventory/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Guests$/i }));
    expect(await screen.findByRole("heading", { name: /Guest Registry/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Bookings$/i }));
    expect(await screen.findByRole("heading", { name: /Reservations & Booking History/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /SQL Queries/i }));
    expect(await screen.findByRole("heading", { name: /Allowlisted SQL Queries/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Database Explorer/i }));
    expect(await screen.findByRole("heading", { name: /Live Entity-Relationship/i })).toBeInTheDocument();
  });

  it("shows explicit error state when dashboard API fails", async () => {
    api.getDashboard.mockRejectedValueOnce(new Error("SQLite database locked"));
    render(<App />);
    expect(await screen.findByText(/Failed to load dashboard: SQLite database locked/i)).toBeInTheDocument();
  });
});
