import apiClient from "./api";

export const reminderService = {
  async listReminders(params = {}) {
    return apiClient.get("/api/v1/reminders", { params });
  },

  async getSummary(timezone = "Asia/Kolkata") {
    return apiClient.get("/api/v1/reminders/summary", { params: { timezone } });
  },

  async getReminder(reminderId) {
    return apiClient.get(`/api/v1/reminders/${reminderId}`);
  },

  async createReminder(payload) {
    return apiClient.post("/api/v1/reminders", payload);
  },

  async updateReminder(reminderId, payload) {
    return apiClient.patch(`/api/v1/reminders/${reminderId}`, payload);
  },

  async snoozeReminder(reminderId, payload) {
    return apiClient.post(`/api/v1/reminders/${reminderId}/snooze`, payload);
  },

  async completeReminder(reminderId) {
    return apiClient.post(`/api/v1/reminders/${reminderId}/complete`, {});
  },

  async cancelReminder(reminderId) {
    return apiClient.delete(`/api/v1/reminders/${reminderId}`);
  },

  async listNotifications(params = { limit: 10 }) {
    return apiClient.get("/api/v1/notifications", { params });
  },

  async markNotificationRead(notificationId) {
    return apiClient.post(`/api/v1/notifications/${notificationId}/read`, {});
  },

  async markAllNotificationsRead() {
    return apiClient.post("/api/v1/notifications/read-all", {});
  },
};

export default reminderService;
