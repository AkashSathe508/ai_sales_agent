import apiClient, { API_BASE_URL, getInMemoryAccessToken } from "./api";

async function _downloadBinary(url, fallbackFilename) {
  const headers = {};
  const token = getInMemoryAccessToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(url, { headers, credentials: "include" });
  if (!response.ok) {
    let detail = `Download failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (body?.detail?.message) {
        detail = body.detail.message;
      }
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  const disposition = response.headers.get("content-disposition") || "";
  const match = /filename="?([^"]+)"?/i.exec(disposition);
  const filename = match?.[1] || fallbackFilename;
  const blob = await response.blob();
  const objectUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(objectUrl);
  return filename;
}

export const proposalService = {
  async getProposals(params = {}) {
    return apiClient.get("/api/v1/proposals", { params });
  },

  async getProposalById(proposalId) {
    return apiClient.get(`/api/v1/proposals/${proposalId}`);
  },

  async updateProposal(proposalId, payload) {
    return apiClient.patch(`/api/v1/proposals/${proposalId}`, payload);
  },

  async approveProposal(proposalId, payload = {}) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/approve`, payload);
  },

  async rejectProposal(proposalId, reason) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/reject`, { reason });
  },

  async requestChanges(proposalId, reason) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/request-changes`, {
      reason,
    });
  },

  async generatePresentation(proposalId) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/presentation`, {});
  },

  async getPresentationMetadata(proposalId) {
    return apiClient.get(`/api/v1/proposals/${proposalId}/presentation`);
  },

  async sendProposalEmail(proposalId, payload = {}) {
    return apiClient.post(
      `/api/v1/proposals/${proposalId}/send-email`,
      payload,
    );
  },

  async generateDocuments(proposalId) {
    return apiClient.post(`/api/v1/proposals/${proposalId}/documents`, {});
  },

  async generateProposalDocuments(payload) {
    return apiClient.post("/api/v1/proposals/generate", payload);
  },

  async downloadDocument(proposalId, format = "pdf", version = null) {
    const params = new URLSearchParams({ format });
    if (version) params.set("version", String(version));
    return _downloadBinary(
      `${API_BASE_URL}/api/v1/proposals/${proposalId}/document/download?${params.toString()}`,
      `${proposalId}.${format}`,
    );
  },

  async downloadPresentation(proposalId, version = null) {
    const query = version ? `?version=${version}` : "";
    return _downloadBinary(
      `${API_BASE_URL}/api/v1/proposals/${proposalId}/presentation/download${query}`,
      `${proposalId}.pptx`,
    );
  },
};
