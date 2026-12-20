import apiClient from "../api/client";

export const intelligenceService = {
  async getOwnVendorTrustScore() {
    const { data } = await apiClient.get("/vendors/trust-score");
    return data;
  },

  async listAdminTrustScores() {
    const { data } = await apiClient.get("/admin/trust-scores");
    return data;
  },

  async recalculateAllTrustScores() {
    const { data } = await apiClient.post("/admin/trust-scores/recalculate");
    return data;
  },

  async recalculateVendorTrustScore(vendorId) {
    const { data } = await apiClient.post(`/intelligence/vendors/${vendorId}/trust/recalculate`);
    return data;
  },
};
