import axios from "axios";

export const TOKEN_STORAGE_KEY = "tagvb_access_token";

function normalizeApiBaseUrl(rawUrl) {
  const trimmed = (rawUrl || "").trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  return trimmed.endsWith("/api/v1") ? trimmed : `${trimmed}/api/v1`;
}

const configuredUrl = (
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  ""
).trim();

export const API_CONFIG_ERROR =
  import.meta.env.PROD && !configuredUrl
    ? "API URL is not configured. Set VITE_API_URL in your deployment environment."
    : null;

if (API_CONFIG_ERROR) {
  console.error(`[TAG-VB] ${API_CONFIG_ERROR}`);
}

export const API_BASE_URL = configuredUrl
  ? normalizeApiBaseUrl(configuredUrl)
  : import.meta.env.PROD
    ? ""
    : "http://localhost:8000/api/v1";

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 15000,
});

apiClient.interceptors.request.use(
  (config) => {
    if (API_CONFIG_ERROR) {
      return Promise.reject(new Error(API_CONFIG_ERROR));
    }
    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const requestUrl = error?.config?.url || "";
    const isAuthAttempt =
      requestUrl.includes("/auth/login") || requestUrl.includes("/auth/register");

    if (status === 401 && !isAuthAttempt) {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      window.dispatchEvent(new Event("tagvb:unauthorized"));
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error, fallbackMessage = "An unexpected error occurred.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
        return field ? `${field}: ${item.msg}` : item.msg;
      })
      .join(" | ");
  }
  return error?.message || fallbackMessage;
}

export default apiClient;
