import apiClient from "../api/client";

export const vendorService = {
  async getDashboard() {
    const { data } = await apiClient.get("/vendors/dashboard");
    return data;
  },

  async getCategories() {
    const { data } = await apiClient.get("/categories");
    return data;
  },

  async getProfile() {
    const { data } = await apiClient.get("/vendors/profile");
    return data;
  },

  async createProfile(payload) {
    const { data } = await apiClient.post("/vendors/profile", payload);
    return data;
  },

  async updateProfile(payload) {
    const { data } = await apiClient.patch("/vendors/profile", payload);
    return data;
  },

  // Portfolio Images
  async listPortfolio() {
    const { data } = await apiClient.get("/vendors/portfolio");
    return data;
  },

  async uploadPortfolioImage(formData) {
    const { data } = await apiClient.post("/vendors/portfolio", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  async setCoverImage(imageId) {
    const { data } = await apiClient.patch(`/vendors/portfolio/${imageId}/cover`);
    return data;
  },

  async deletePortfolioImage(imageId) {
    await apiClient.delete(`/vendors/portfolio/${imageId}`);
  },

  // Verification Documents
  async getVerification() {
    const { data } = await apiClient.get("/vendors/verification");
    return data;
  },

  async uploadVerificationDocument(formData) {
    const { data } = await apiClient.post("/vendors/verification/documents", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },

  async downloadOwnDocument(documentId) {
    const { data } = await apiClient.get(
      `/vendors/verification/documents/${documentId}/download`,
      { responseType: "blob" }
    );
    return data;
  },

  // Services CRUD
  async listServices() {
    const { data } = await apiClient.get("/vendors/services");
    return data;
  },

  async createService(payload) {
    const { data } = await apiClient.post("/vendors/services", payload);
    return data;
  },

  async updateService(serviceId, payload) {
    const { data } = await apiClient.patch(`/vendors/services/${serviceId}`, payload);
    return data;
  },

  async deleteService(serviceId) {
    await apiClient.delete(`/vendors/services/${serviceId}`);
  },

  // Packages CRUD
  async listPackages() {
    const { data } = await apiClient.get("/vendors/packages");
    return data;
  },

  async createPackage(payload) {
    const { data } = await apiClient.post("/vendors/packages", payload);
    return data;
  },

  async updatePackage(packageId, payload) {
    const { data } = await apiClient.patch(`/vendors/packages/${packageId}`, payload);
    return data;
  },

  async deletePackage(packageId) {
    await apiClient.delete(`/vendors/packages/${packageId}`);
  },

  // Availability
  async listAvailability(params = {}) {
    const { data } = await apiClient.get("/vendors/availability", { params });
    return data;
  },

  async createAvailability(payload) {
    const { data } = await apiClient.post("/vendors/availability", payload);
    return data;
  },

  async updateAvailability(slotId, payload) {
    const { data } = await apiClient.patch(`/vendors/availability/${slotId}`, payload);
    return data;
  },

  async deleteAvailability(slotId) {
    await apiClient.delete(`/vendors/availability/${slotId}`);
  },
};
