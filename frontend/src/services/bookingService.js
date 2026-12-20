import apiClient from "../api/client";

export const bookingService = {
  // Customer
  async createIndividual(payload) {
    const { data } = await apiClient.post("/bookings/individual", payload);
    return data;
  },

  async createBundle(payload) {
    const { data } = await apiClient.post("/bookings/bundle", payload);
    return data;
  },

  async listMyBookings() {
    const { data } = await apiClient.get("/bookings/my");
    return data;
  },

  async getMyBooking(bookingId) {
    const { data } = await apiClient.get(`/bookings/my/${bookingId}`);
    return data;
  },

  async cancelMyBooking(bookingId, reason) {
    const { data } = await apiClient.post(`/bookings/my/${bookingId}/cancel`, { reason });
    return data;
  },

  // Vendor
  async listVendorRequests() {
    const { data } = await apiClient.get("/bookings/vendor/requests");
    return data;
  },

  async acceptVendorRequest(itemId, notes = null) {
    const { data } = await apiClient.post(`/bookings/vendor/requests/${itemId}/accept`, { notes });
    return data;
  },

  async rejectVendorRequest(itemId, notes = null) {
    const { data } = await apiClient.post(`/bookings/vendor/requests/${itemId}/reject`, { notes });
    return data;
  },

  async completeVendorRequest(itemId) {
    const { data } = await apiClient.post(`/bookings/vendor/requests/${itemId}/complete`);
    return data;
  },

  // Admin
  async listAllAdmin(status = "") {
    const params = status ? { status } : undefined;
    const { data } = await apiClient.get("/bookings/admin/all", { params });
    return data;
  },

  async cancelAdmin(bookingId, reason) {
    const { data } = await apiClient.post(`/bookings/admin/${bookingId}/cancel`, { reason });
    return data;
  },

  async completeItemAdmin(itemId) {
    const { data } = await apiClient.post(`/bookings/admin/items/${itemId}/complete`);
    return data;
  },
};
