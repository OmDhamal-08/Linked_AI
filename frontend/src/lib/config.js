export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1").replace(/\/$/, "");

export const APP_NAME = import.meta.env.VITE_APP_NAME ?? "Linkdine AI";

export const MOCK_PAYMENTS_ENABLED = import.meta.env.VITE_ENABLE_MOCK_PAYMENTS === "true";

export const REQUEST_TIMEOUT_MS = 60_000;
