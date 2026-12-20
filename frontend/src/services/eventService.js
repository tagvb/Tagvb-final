import apiClient from "../api/client";

export const eventService = {
  async listEvents() {
    const { data } = await apiClient.get("/events");
    return data;
  },

  async createEvent(payload) {
    const { data } = await apiClient.post("/events", payload);
    return data;
  },

  async getEvent(eventId) {
    const { data } = await apiClient.get(`/events/${eventId}`);
    return data;
  },

  async updateEvent(eventId, payload) {
    const { data } = await apiClient.patch(`/events/${eventId}`, payload);
    return data;
  },

  async deleteEvent(eventId) {
    await apiClient.delete(`/events/${eventId}`);
  },

  async updateRequirements(eventId, requiredCategories) {
    const { data } = await apiClient.put(`/events/${eventId}/requirements`, {
      required_categories: requiredCategories,
    });
    return data;
  },

  async optimizeEvent(eventId, params = {}) {
    const { data } = await apiClient.post(`/events/${eventId}/optimize`, params);
    return data;
  },

  async listOptimizationRuns(eventId) {
    const { data } = await apiClient.get(`/events/${eventId}/optimization-runs`);
    return data;
  },
};
