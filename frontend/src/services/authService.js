import apiClient from "./api";

let refreshInFlight = null;

export const authService = {
  async register(payload) {
    return apiClient.post("/api/v1/auth/register", payload);
  },

  async login(payload) {
    return apiClient.post("/api/v1/auth/login", payload);
  },

  async refresh() {
    if (!refreshInFlight) {
      refreshInFlight = apiClient
        .post("/api/v1/auth/refresh", {})
        .finally(() => {
          refreshInFlight = null;
        });
    }
    return refreshInFlight;
  },

  async logout() {
    return apiClient.post("/api/v1/auth/logout", {});
  },

  async getMe() {
    return apiClient.get("/api/v1/auth/me");
  },

  async updateMe(payload) {
    return apiClient.patch("/api/v1/auth/me", payload);
  },

  async changePassword(payload) {
    return apiClient.post("/api/v1/auth/change-password", payload);
  },

  async listTeamMembers(params = {}) {
    return apiClient.get("/api/v1/auth/users", { params });
  },

  async inviteUser(payload) {
    return apiClient.post("/api/v1/auth/users", payload);
  },

  async updateTeamMember(userId, payload) {
    return apiClient.patch(`/api/v1/auth/users/${userId}`, payload);
  },

  async deactivateTeamMember(userId) {
    return apiClient.post(`/api/v1/auth/users/${userId}/deactivate`, {});
  },

  async reactivateTeamMember(userId) {
    return apiClient.post(`/api/v1/auth/users/${userId}/reactivate`, {});
  },

  async resetMemberPassword(userId, payload = {}) {
    return apiClient.post(
      `/api/v1/auth/users/${userId}/reset-password`,
      payload,
    );
  },

  async getTeamAuditLogs(limit = 30) {
    return apiClient.get("/api/v1/auth/users/audit", { params: { limit } });
  },
};
