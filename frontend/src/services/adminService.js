import apiClient from "../api/client";

export const adminService = {
  async getDashboard() {
    const { data } = await apiClient.get("/admin/dashboard");
    return data;
  },

  async getProfile() {
    const { data } = await apiClient.get("/admin/profile");
    return data;
  },

  async updateProfile(payload) {
    const { data } = await apiClient.patch("/admin/profile", payload);
    return data;
  },

  async listCustomers(params = {}) {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
    );
    const { data } = await apiClient.get("/admin/customers", { params: cleaned });
    return data;
  },

  async getCustomerDetail(customerUserId) {
    const { data } = await apiClient.get(`/admin/customers/${customerUserId}`);
    return data;
  },

  async updateCustomerStatus(customerUserId, accountStatus) {
    const { data } = await apiClient.patch(`/admin/customers/${customerUserId}/status`, {
      account_status: accountStatus,
    });
    return data;
  },

  async listVendors(params = {}) {
    const cleaned = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
    );
    const { data } = await apiClient.get("/admin/vendors", { params: cleaned });
    return data;
  },

  async getVendorDetail(vendorUserId) {
    const { data } = await apiClient.get(`/admin/vendors/${vendorUserId}`);
    return data;
  },

  async approveVendor(vendorUserId, verificationNotes = null) {
    const { data } = await apiClient.post(`/admin/vendors/${vendorUserId}/approve`, {
      verification_notes: verificationNotes,
    });
    return data;
  },

  async rejectVendor(vendorUserId, reason) {
    const { data } = await apiClient.post(`/admin/vendors/${vendorUserId}/reject`, {
      reason,
    });
    return data;
  },

  async updateVendorStatus(vendorUserId, accountStatus) {
    const { data } = await apiClient.patch(`/admin/vendors/${vendorUserId}/status`, {
      account_status: accountStatus,
    });
    return data;
  },

  async reviewVendorDocument(vendorUserId, documentId, reviewStatus, reviewerNotes = null) {
    const { data } = await apiClient.patch(
      `/admin/vendors/${vendorUserId}/documents/${documentId}`,
      {
        review_status: reviewStatus,
        reviewer_notes: reviewerNotes,
      }
    );
    return data;
  },

  async downloadVendorDocument(vendorUserId, documentId) {
    const { data } = await apiClient.get(
      `/admin/vendors/${vendorUserId}/documents/${documentId}/download`,
      { responseType: "blob" }
    );
    return data;
  },
};
