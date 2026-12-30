import axios from 'axios';

const rawApiUrl = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api').trim().replace(/\/+$/, '');
export const API_BASE_URL = rawApiUrl.endsWith('/api') ? rawApiUrl : `${rawApiUrl}/api`;

const ACCESS_TOKEN_KEY = 'tech_km_token';
const REFRESH_TOKEN_KEY = 'tech_km_refresh_token';
const USER_KEY = 'tech_km_user';
const REMEMBER_KEY = 'tech_km_remember';

const AUTH_ROUTES = ['/login', '/register', '/forgot-password', '/reset-password'];

function getStorage(preferPersistent = null) {
  if (typeof window === 'undefined') return null;
  if (preferPersistent === true) return window.localStorage;
  if (preferPersistent === false) return window.sessionStorage;

  if (window.localStorage.getItem(ACCESS_TOKEN_KEY) || window.localStorage.getItem(REFRESH_TOKEN_KEY)) {
    return window.localStorage;
  }
  if (window.sessionStorage.getItem(ACCESS_TOKEN_KEY) || window.sessionStorage.getItem(REFRESH_TOKEN_KEY)) {
    return window.sessionStorage;
  }
  return window.localStorage;
}

export function getAccessToken() {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(ACCESS_TOKEN_KEY) || window.sessionStorage.getItem(ACCESS_TOKEN_KEY) || null;
}

export function getRefreshToken() {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(REFRESH_TOKEN_KEY) || window.sessionStorage.getItem(REFRESH_TOKEN_KEY) || null;
}

export function getStoredUser() {
  if (typeof window === 'undefined') return null;
  const raw = window.localStorage.getItem(USER_KEY) || window.sessionStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveAuthSession({ accessToken, refreshToken, user, rememberMe }) {
  if (typeof window === 'undefined') return;
  const persist = rememberMe !== undefined
    ? Boolean(rememberMe)
    : window.localStorage.getItem(REMEMBER_KEY) !== 'false';

  // Clear opposite storage first so tokens never go stale across tabs
  const target = getStorage(persist);
  const other = getStorage(!persist);

  if (other) {
    other.removeItem(ACCESS_TOKEN_KEY);
    other.removeItem(REFRESH_TOKEN_KEY);
    other.removeItem(USER_KEY);
  }

  if (target) {
    if (accessToken) target.setItem(ACCESS_TOKEN_KEY, accessToken);
    if (refreshToken) target.setItem(REFRESH_TOKEN_KEY, refreshToken);
    if (user) target.setItem(USER_KEY, JSON.stringify(user));
  }
  window.localStorage.setItem(REMEMBER_KEY, persist ? 'true' : 'false');
}

export function clearAuthSession() {
  if (typeof window === 'undefined') return;
  [window.localStorage, window.sessionStorage].forEach((store) => {
    store.removeItem(ACCESS_TOKEN_KEY);
    store.removeItem(REFRESH_TOKEN_KEY);
    store.removeItem(USER_KEY);
  });
}

function isOnAuthRoute() {
  if (typeof window === 'undefined') return false;
  return AUTH_ROUTES.some((route) => window.location.pathname.startsWith(route));
}

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request Interceptor: Attach short-lived JWT access token
api.interceptors.request.use(
  (config) => {
    const token = getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Single-flight refresh queue to prevent parallel 401 token refresh stampedes
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// Response Interceptor: Transparently refresh expired access tokens using DB-backed refresh token
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    const requestUrl = originalRequest?.url || '';

    const isAuthEndpoint =
      requestUrl.includes('/auth/login') ||
      requestUrl.includes('/auth/register') ||
      requestUrl.includes('/auth/refresh') ||
      requestUrl.includes('/auth/forgot-password') ||
      requestUrl.includes('/auth/reset-password');

    if (status === 401 && !originalRequest?._retry && !isAuthEndpoint) {
      const refreshToken = getRefreshToken();
      if (!refreshToken) {
        clearAuthSession();
        window.dispatchEvent(new CustomEvent('auth:sessionExpired'));
        if (!isOnAuthRoute()) {
          window.location.href = '/login?reason=expired';
        }
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((newToken) => {
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            return api(originalRequest);
          })
          .catch((queueErr) => Promise.reject(queueErr));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const refreshResp = await axios.post(`${API_BASE_URL}/auth/refresh`, {
          refresh_token: refreshToken,
        });
        const { access_token, refresh_token: newRefreshToken, user } = refreshResp.data;
        saveAuthSession({
          accessToken: access_token,
          refreshToken: newRefreshToken,
          user,
        });
        processQueue(null, access_token);
        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        clearAuthSession();
        window.dispatchEvent(new CustomEvent('auth:sessionExpired'));
        if (!isOnAuthRoute()) {
          window.location.href = '/login?reason=expired';
        }
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export default api;
