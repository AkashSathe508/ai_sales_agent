import apiClient, { API_BASE_URL, getInMemoryAccessToken } from "./api";
const WORKFLOW_TIMEOUT_MS = 240000;

export const agentService = {
  /** Run the multi-agent workflow (non-streaming). */
  async runWorkflow(payload) {
    const body = {
      query: String(payload.query || "").trim(),
      auto_approve: Boolean(payload.auto_approve ?? payload.autoApprove),
    };
    if (payload.requested_seats)
      body.requested_seats = Number(payload.requested_seats);
    if (payload.roi_assumptions) body.roi_assumptions = payload.roi_assumptions;
    return apiClient.post("/api/v1/agent/run", body, {
      timeout: WORKFLOW_TIMEOUT_MS,
    });
  },

  /** Stream workflow stage events via SSE and resolve with the final result. */
  async runWorkflowStream(payload, onStage) {
    const headers = { "Content-Type": "application/json" };
    const token = getInMemoryAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), WORKFLOW_TIMEOUT_MS);

    const body = {
      query: String(payload.query || "").trim(),
      auto_approve: Boolean(payload.auto_approve ?? payload.autoApprove),
    };
    if (payload.requested_seats)
      body.requested_seats = Number(payload.requested_seats);
    if (payload.roi_assumptions) body.roi_assumptions = payload.roi_assumptions;

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/agent/run/stream`, {
        method: "POST",
        headers,
        credentials: "include",
        body: JSON.stringify(body),
        signal: controller.signal,
      });

      if (!response.ok || !response.body) {
        let detail = `Request failed (${response.status})`;
        try {
          const errJson = await response.json();
          if (errJson?.detail) {
            detail = Array.isArray(errJson.detail)
              ? errJson.detail.map((i) => i.msg || JSON.stringify(i)).join("; ")
              : errJson.detail;
          }
        } catch {
          // ignore parse error
        }
        throw new Error(detail);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalResult = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";

        for (const frame of frames) {
          let eventType = "message";
          let dataStr = "";
          for (const line of frame.split("\n")) {
            if (line.startsWith("event: ")) eventType = line.slice(7).trim();
            else if (line.startsWith("data: ")) dataStr += line.slice(6);
          }
          if (!dataStr) continue;
          const parsed = JSON.parse(dataStr);
          if (eventType === "stage" && onStage) {
            onStage(parsed);
          } else if (eventType === "error") {
            throw new Error(parsed.detail || "Agent workflow failed");
          } else if (eventType === "result") {
            finalResult = parsed;
          }
        }
      }

      if (!finalResult) {
        throw new Error("Workflow stream ended without a final result");
      }
      return finalResult;
    } finally {
      clearTimeout(timer);
    }
  },

  async listRuns() {
    return apiClient.get("/api/v1/agent/runs");
  },

  async getRunStatus(runId) {
    return apiClient.get(`/api/v1/agent/runs/${runId}`);
  },

  async getDashboardSummary() {
    return apiClient.get("/api/v1/dashboard/summary");
  },

  async getHealth() {
    return apiClient.get("/health");
  },

  async globalSearch(query) {
    return apiClient.get("/api/v1/search", { params: { q: query } });
  },
};
