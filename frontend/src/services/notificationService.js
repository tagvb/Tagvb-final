import apiClient from "../api/client";

export const notificationService = {
  async list(unreadOnly = false) {
    const { data } = await apiClient.get("/notifications", {
      params: { unread_only: unreadOnly },
    });
    return data;
  },

  async markRead(notificationId) {
    const { data } = await apiClient.patch(`/notifications/${notificationId}/read`);
    window.dispatchEvent(new Event("tagvb:notifications-updated"));
    return data;
  },

  async markAllRead() {
    const { data } = await apiClient.post("/notifications/read-all");
    window.dispatchEvent(new Event("tagvb:notifications-updated"));
    return data;
  },
};
