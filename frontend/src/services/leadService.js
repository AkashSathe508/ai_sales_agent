import apiClient from "./api";

export const leadService = {
  async getLeads(params = {}) {
    return apiClient.get("/api/v1/leads", { params });
  },

  async getLeadById(leadId) {
    return apiClient.get(`/api/v1/leads/${leadId}`);
  },

  async updateLead(leadId, payload) {
    return apiClient.patch(`/api/v1/leads/${leadId}`, payload);
  },

  async deleteLead(leadId) {
    return apiClient.delete(`/api/v1/leads/${leadId}`);
  },
};
