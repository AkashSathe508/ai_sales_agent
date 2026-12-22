import apiClient, { API_BASE_URL, getInMemoryAccessToken } from "./api";

export const documentService = {
  async getTree() {
    return apiClient.get("/api/v1/knowledge/tree");
  },

  async createFolder(payload) {
    return apiClient.post("/api/v1/knowledge/folders", payload);
  },

  async renameFolder(folderId, name) {
    return apiClient.patch(`/api/v1/knowledge/folders/${folderId}`, { name });
  },

  async deleteFolder(folderId) {
    return apiClient.delete(
      `/api/v1/knowledge/folders/${folderId}?confirm=true`,
    );
  },

  async uploadDocuments({ files, folderId, folderName }) {
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }
    if (folderId) formData.append("folder_id", folderId);
    if (folderName) formData.append("folder_name", folderName);

    return apiClient.post("/api/v1/knowledge/documents/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 120000,
    });
  },

  async importZip(file) {
    const formData = new FormData();
    formData.append("file", file);
    return apiClient.post("/api/v1/knowledge/import-zip", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 120000,
    });
  },

  async getDocumentContent(docId) {
    return apiClient.get(`/api/v1/knowledge/documents/${docId}/content`);
  },

  async getDocumentChunks(docId) {
    return apiClient.get(`/api/v1/knowledge/documents/${docId}/chunks`);
  },

  async reindexDocument(docId) {
    return apiClient.post(`/api/v1/knowledge/documents/${docId}/reindex`);
  },

  async moveDocument(docId, folderId) {
    return apiClient.patch(`/api/v1/knowledge/documents/${docId}`, {
      folder_id: folderId,
    });
  },

  async deleteDocument(docId) {
    return apiClient.delete(`/api/v1/knowledge/documents/${docId}`);
  },

  async downloadDocument(docId, filename) {
    const headers = {};
    const token = getInMemoryAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;

    const res = await fetch(
      `${API_BASE_URL}/api/v1/knowledge/documents/${docId}/download`,
      {
        headers,
        credentials: "include",
      },
    );
    if (!res.ok) throw new Error(`Download failed (${res.status})`);
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};
