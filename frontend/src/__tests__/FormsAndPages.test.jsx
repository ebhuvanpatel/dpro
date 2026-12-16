import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi, describe, it, expect, beforeEach } from "vitest";
import HotelsPage from "../pages/HotelsPage";
import BookingsPage from "../pages/BookingsPage";
import SqlQueriesPage from "../pages/SqlQueriesPage";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: {
    getHotels: vi.fn(),
    getHotelCities: vi.fn(),
    createHotel: vi.fn(),
    getRooms: vi.fn(),
    getGuests: vi.fn(),
    getBookings: vi.fn(),
    createBooking: vi.fn(),
    cancelBooking: vi.fn(),
    exportBookingsCsvUrl: vi.fn(() => "/api/bookings/export"),
    getSqlQueries: vi.fn(),
    executeSqlQuery: vi.fn(),
  },
}));

describe("Form Validation, Error Handling, and Button Actions", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("validates hotel form inputs and submits valid hotel to backend", async () => {
    const user = userEvent.setup();
    const notify = vi.fn();
    api.getHotels.mockResolvedValue([]);
    api.getHotelCities.mockResolvedValue([]);
    api.createHotel.mockResolvedValue({ hotel_id: 10, name: "Coastline Inn" });

    render(<HotelsPage notify={notify} />);
    await user.click(await screen.findByRole("button", { name: /Add Hotel/i }));

    // Submit blank form -> client validation blocks API call
    await user.click(screen.getByRole("button", { name: /Save Hotel/i }));
    expect(await screen.findByText("Hotel name is required")).toBeInTheDocument();
    expect(screen.getByText("City is required")).toBeInTheDocument();
    expect(api.createHotel).not.toHaveBeenCalled();

    // Fill valid values and submit
    await user.type(screen.getByLabelText(/Hotel Name/i), "Coastline Inn");
    await user.type(screen.getByLabelText(/^City/i), "Kochi");
    await user.type(screen.getByLabelText(/Address/i), "1 Marine Walk");
    await user.type(screen.getByLabelText(/Phone/i), "9876543210");
    await user.type(screen.getByLabelText(/Email/i), "stay@coastline.test");

    await user.click(screen.getByRole("button", { name: /Save Hotel/i }));

    await waitFor(() => {
      expect(api.createHotel).toHaveBeenCalledTimes(1);
    });
    expect(notify).toHaveBeenCalledWith("Hotel saved to SQLite database.", "success");
  });

  it("prevents invalid booking dates and surfaces backend overlap error without showing success", async () => {
    const user = userEvent.setup();
    const notify = vi.fn();
    api.getBookings.mockResolvedValue([]);
    api.getHotels.mockResolvedValue([{ hotel_id: 1, name: "Grand Hotel", city: "Mumbai" }]);
    api.getRooms.mockResolvedValue([
      { room_id: 2, hotel_id: 1, room_number: "202", room_type: "Deluxe", price: 5000, status: "Active" },
    ]);
    api.getGuests.mockResolvedValue([
      { guest_id: 1, first_name: "Aarav", last_name: "Sharma", email: "aarav@test.com" },
    ]);
    api.createBooking.mockRejectedValueOnce(
      new Error("Room 202 is already booked from 2026-12-20 to 2026-12-22 (Booking #1)")
    );

    render(<BookingsPage notify={notify} />);
    await user.click(await screen.findByRole("button", { name: /New Booking/i }));

    const ciInput = screen.getByLabelText(/Check-In Date/i);
    const coInput = screen.getByLabelText(/Check-Out Date/i);

    await user.clear(ciInput);
    await user.type(ciInput, "2026-12-22");
    await user.clear(coInput);
    await user.type(coInput, "2026-12-20");
    await user.click(screen.getByRole("button", { name: /Confirm Booking/i }));

    expect(
      await screen.findByText(/Check-out date must be strictly after check-in date/i)
    ).toBeInTheDocument();
    expect(api.createBooking).not.toHaveBeenCalled();

    // Fix dates so backend is called and returns 409 conflict
    await user.clear(ciInput);
    await user.type(ciInput, "2026-12-20");
    await user.clear(coInput);
    await user.type(coInput, "2026-12-23");

    // Verify estimated total (3 nights * 5000 = 15,000)
    expect(screen.getByText(/3 night\(s\)/i)).toBeInTheDocument();
    expect(screen.getByText(/₹15,000/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Confirm Booking/i }));

    expect(
      await screen.findByText(/Room 202 is already booked from 2026-12-20 to 2026-12-22/i)
    ).toBeInTheDocument();
    expect(notify).toHaveBeenCalledWith(
      "Room 202 is already booked from 2026-12-20 to 2026-12-22 (Booking #1)",
      "error"
    );
  });

  it("requires confirmation for SQL Query 10 and executes 5% price update", async () => {
    const user = userEvent.setup();
    const notify = vi.fn();
    const onDataChanged = vi.fn();

    api.getSqlQueries.mockResolvedValue([
      { id: 1, title: "Hotels Overview", description: "Join", category: "Joins", is_write: false, sql: "SELECT 1;" },
      { id: 10, title: "Increase All Room Prices by 5% (UPDATE)", description: "Update", category: "DML", is_write: true, sql: "UPDATE rooms SET price = ROUND(price * 1.05, 2);" },
    ]);
    api.executeSqlQuery.mockResolvedValue({
      query_id: 10,
      title: "Increase All Room Prices by 5% (UPDATE)",
      sql: "UPDATE rooms SET price = ROUND(price * 1.05, 2);",
      is_write: true,
      status: "success",
      columns: ["room_id", "price"],
      rows: [{ room_id: 1, price: 4725 }],
      row_count: 1,
      affected_rows: 12,
      execution_time_ms: 1.2,
      error: null,
    });

    render(<SqlQueriesPage notify={notify} onDataChanged={onDataChanged} />);
    const select = await screen.findByLabelText(/Select Predefined Query/i);
    await user.selectOptions(select, "10");

    await user.click(screen.getByRole("button", { name: /Execute SQL/i }));
    expect(await screen.findByText(/Confirm 5% Room Price Update/i)).toBeInTheDocument();
    expect(api.executeSqlQuery).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: /Confirm Update/i }));

    await waitFor(() => {
      expect(api.executeSqlQuery).toHaveBeenCalledWith(10, true);
    });
    expect(onDataChanged).toHaveBeenCalled();
    expect(await screen.findByText("4725")).toBeInTheDocument();
  });
});
