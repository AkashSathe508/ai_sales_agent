import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

let accessTokenMemory = null;
let refreshPromise = null;
let onAuthFailure = null;

export function setInMemoryAccessToken(token) {
  accessTokenMemory = token || null;
}

export function getInMemoryAccessToken() {
  return accessTokenMemory;
}

export function registerAuthFailureHandler(handler) {
  onAuthFailure = handler;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 60000,
});

apiClient.interceptors.request.use(
  (config) => {
    if (accessTokenMemory) {
      config.headers.Authorization = `Bearer ${accessTokenMemory}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

async function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = axios
      .post(
        `${API_BASE_URL}/api/v1/auth/refresh`,
        {},
        { withCredentials: true },
      )
      .then((res) => {
        const nextToken = res.data?.access_token;
        setInMemoryAccessToken(nextToken);
        return nextToken;
      })
      .catch((err) => {
        setInMemoryAccessToken(null);
        throw err;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

apiClient.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    const original = error.config;
    const isAuthEndpoint =
      original?.url?.includes("/auth/login") ||
      original?.url?.includes("/auth/register") ||
      original?.url?.includes("/auth/refresh");

    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !isAuthEndpoint
    ) {
      original._retry = true;
      try {
        const newToken = await refreshAccessToken();
        if (newToken) {
          original.headers.Authorization = `Bearer ${newToken}`;
          return apiClient(original);
        }
      } catch {
        onAuthFailure?.();
      }
    }

    const detail =
      error.response?.data?.detail || error.response?.data?.error?.message;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg || JSON.stringify(item)).join("; ")
      : detail || error.message || "API request failed";
    return Promise.reject(new Error(message));
  },
);

export default apiClient;
