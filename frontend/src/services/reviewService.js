import apiClient from "../api/client";

export const reviewService = {
  async submitReview(payload) {
    const { data } = await apiClient.post("/reviews", payload);
    return data;
  },

  async getVendorReviews(vendorId) {
    const { data } = await apiClient.get(`/reviews/vendor/${vendorId}`);
    return data;
  },

  async listAllAdmin(status = "") {
    const params = status ? { status } : undefined;
    const { data } = await apiClient.get("/reviews/admin/all", { params });
    return data;
  },

  async moderateReview(reviewId, moderationStatus, reason) {
    const { data } = await apiClient.patch(`/reviews/admin/${reviewId}/moderate`, {
      moderation_status: moderationStatus,
      reason,
    });
    return data;
  },
};
