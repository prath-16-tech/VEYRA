import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const DEMO_MODE_KEY = 'veyra_app_mode';
export const USE_MOCK_API = (() => {
  try { return localStorage.getItem(DEMO_MODE_KEY) === 'demo' || (localStorage.getItem(DEMO_MODE_KEY) !== 'real' && import.meta.env.VITE_USE_MOCK_API === 'true'); }
  catch { return import.meta.env.VITE_USE_MOCK_API === 'true'; }
})();

export function setAppMode(mode: 'demo' | 'real') {
  localStorage.setItem(DEMO_MODE_KEY, mode);
  sessionStorage.removeItem('veyra_session_v1');
}

// Real backend for login, signup and documents. Other pages stay on demo data.
export const USE_REAL_CORE = import.meta.env.VITE_REAL_CORE === 'true';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
  headers: {
    'Content-Type': 'application/json',
  },
});

let inMemoryAccessToken: string | null = null;
let inMemoryRefreshToken: string | null = null;
let refreshRequest: Promise<{ access_token: string; refresh_token: string }> | null = null;

export function setApiAccessToken(token: string | null) {
  inMemoryAccessToken = token;
}

export function setApiRefreshToken(token: string | null) {
  inMemoryRefreshToken = token;
}

apiClient.interceptors.request.use((config) => {
  if (inMemoryAccessToken) {
    config.headers.Authorization = `Bearer ${inMemoryAccessToken}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error?.config;
    const isAuthRequest = String(original?.url ?? '').includes('/auth/login') || String(original?.url ?? '').includes('/auth/refresh');
    if (error?.response?.status === 401 && original && !original.__veyraRetried && !isAuthRequest && inMemoryRefreshToken) {
      original.__veyraRetried = true;
      try {
        refreshRequest ??= axios.post(`${API_BASE_URL}/auth/refresh`, { refresh_token: inMemoryRefreshToken }, { timeout: 15000 })
          .then((result) => result.data)
          .finally(() => { refreshRequest = null; });
        const tokens = await refreshRequest;
        setApiAccessToken(tokens.access_token);
        setApiRefreshToken(tokens.refresh_token);
        window.dispatchEvent(new CustomEvent('veyra:tokens-refreshed', { detail: tokens }));
        original.headers = original.headers ?? {};
        original.headers.Authorization = `Bearer ${tokens.access_token}`;
        return apiClient.request(original);
      } catch {
        setApiAccessToken(null);
        setApiRefreshToken(null);
        window.dispatchEvent(new Event('veyra:session-expired'));
      }
    }
    const message =
      error?.response?.data?.detail ||
      error?.response?.data?.message ||
      error?.message ||
      'An unexpected network error occurred.';
    return Promise.reject(new Error(message));
  }
);
