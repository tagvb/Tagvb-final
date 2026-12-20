import apiClient from "../api/client";

export const authService = {
  async registerCustomer(payload) {
    const { data } = await apiClient.post("/auth/register/customer", payload);
    return data;
  },

  async registerVendor(payload) {
    const { data } = await apiClient.post("/auth/register/vendor", payload);
    return data;
  },

  async login(payload) {
    const { data } = await apiClient.post("/auth/login", payload);
    return data;
  },

  async getMe() {
    const { data } = await apiClient.get("/auth/me");
    return data;
  },

  async updateMe(payload) {
    const { data } = await apiClient.patch("/auth/me", payload);
    return data;
  },

  async getCustomerDashboard() {
    const { data } = await apiClient.get("/customers/dashboard");
    return data;
  },

  async getVendorDashboard() {
    const { data } = await apiClient.get("/vendors/dashboard");
    return data;
  },

  async getAdminDashboard() {
    const { data } = await apiClient.get("/admin/dashboard");
    return data;
  },

  async getAdminUsers(role = "") {
    const params = role ? { role } : undefined;
    const { data } = await apiClient.get("/admin/users", { params });
    return data;
  },
};
