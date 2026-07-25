import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";

// Point at your API gateway; overridden per-environment via app.config.js/EAS secrets.
export const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const ACCESS_TOKEN_KEY = "verifyescrow_access_token";
const REFRESH_TOKEN_KEY = "verifyescrow_refresh_token";

// expo-secure-store has no web implementation; localStorage is an
// acceptable fallback there since browser dev/demo sessions aren't holding
// tokens as sensitively as a native keychain would anyway.
export const tokenStorage =
  Platform.OS === "web"
    ? {
        async getAccessToken() {
          return window.localStorage.getItem(ACCESS_TOKEN_KEY);
        },
        async getRefreshToken() {
          return window.localStorage.getItem(REFRESH_TOKEN_KEY);
        },
        async setTokens(accessToken: string, refreshToken: string) {
          window.localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
          window.localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
        },
        async clear() {
          window.localStorage.removeItem(ACCESS_TOKEN_KEY);
          window.localStorage.removeItem(REFRESH_TOKEN_KEY);
        },
      }
    : {
        async getAccessToken() {
          return SecureStore.getItemAsync(ACCESS_TOKEN_KEY);
        },
        async getRefreshToken() {
          return SecureStore.getItemAsync(REFRESH_TOKEN_KEY);
        },
        async setTokens(accessToken: string, refreshToken: string) {
          await SecureStore.setItemAsync(ACCESS_TOKEN_KEY, accessToken);
          await SecureStore.setItemAsync(REFRESH_TOKEN_KEY, refreshToken);
        },
        async clear() {
          await SecureStore.deleteItemAsync(ACCESS_TOKEN_KEY);
          await SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY);
        },
      };

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

apiClient.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  const token = await tokenStorage.getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = await tokenStorage.getRefreshToken();
  if (!refreshToken) return null;

  try {
    const { data } = await axios.post(`${API_BASE_URL}/api/auth/refresh`, {
      refresh_token: refreshToken,
    });
    await tokenStorage.setTokens(data.access_token, data.refresh_token);
    return data.access_token as string;
  } catch {
    await tokenStorage.clear();
    return null;
  }
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined;

    if (error.response?.status === 401 && original && !original._retried) {
      original._retried = true;
      refreshInFlight = refreshInFlight ?? refreshAccessToken();
      const newToken = await refreshInFlight;
      refreshInFlight = null;

      if (newToken) {
        original.headers = original.headers ?? {};
        original.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(original);
      }
    }

    return Promise.reject(error);
  }
);

/** Generates a fresh Idempotency-Key for payment/QR-scan style mutations. */
export function newIdempotencyKey(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
