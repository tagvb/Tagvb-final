import apiClient from "../api/client";

export const customerService = {
  async getDashboard() {
    const { data } = await apiClient.get("/customers/dashboard");
    return data;
  },

  async getProfile() {
    const { data } = await apiClient.get("/customers/profile");
    return data;
  },

  async updateProfile(payload) {
    const { data } = await apiClient.patch("/customers/profile", payload);
    return data;
  },

  async getCategories() {
    const { data } = await apiClient.get("/customers/categories");
    return data;
  },

  async listVendors(params = {}) {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
    );
    const { data } = await apiClient.get("/customers/vendors", { params: cleaned });
    return data;
  },

  async getVendorDetail(vendorId) {
    const { data } = await apiClient.get(`/customers/vendors/${vendorId}`);
    return data;
  },
};
