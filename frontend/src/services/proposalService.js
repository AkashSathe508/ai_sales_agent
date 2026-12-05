import apiClient, { API_BASE_URL, getInMemoryAccessToken } from './api';

export const proposalService = {
  async getProposals(params = {}) {
    return apiClient.get('/api/v1/proposals', { params });
  },

  async getProposalById(proposalId) {
    return apiClient.get(`/api/v1/proposals/${proposalId}`);
  },

  async approveProposal(proposalId, payload = {}) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/approve`, payload);
  },

  async rejectProposal(proposalId, reason) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/reject`, { reason });
  },

  async requestChanges(proposalId, reason) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/request-changes`, { reason });
  },

  async generatePresentation(proposalId) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/presentation`, {});
  },

  async getPresentationMetadata(proposalId) {
    return apiClient.get(`/api/v1/proposals/${proposalId}/presentation`);
  },

  async sendProposalEmail(proposalId, payload = {}) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/send-email`, payload);
  },

  async downloadPresentation(proposalId, version = null) {
    const headers = {};
    const token = getInMemoryAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;

    const query = version ? `?version=${version}` : '';
    const response = await fetch(
      `${API_BASE_URL}/api/v1/proposals/${proposalId}/presentation/download${query}`,
      { headers, credentials: 'include' }
    );
    if (!response.ok) {
      let detail = `Download failed (${response.status})`;
      try {
        const body = await response.json();
        if (body?.detail) detail = body.detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    const disposition = response.headers.get('content-disposition') || '';
    const match = /filename="?([^"]+)"?/i.exec(disposition);
    const filename = match?.[1] || `${proposalId}.pptx`;
    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
