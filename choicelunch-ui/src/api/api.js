/**
 * api.js — all backend calls in one place.
 *
 * Every function here talks to the FastAPI server running at localhost:8000.
 * If a request fails, we throw an Error with the server's message so pages
 * can catch it and show the user something useful.
 *
 * Pattern: fetch → check ok → parse JSON → return data
 */

const BASE = "http://localhost:8000";

async function request(method, path, body) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);

  const res = await fetch(`${BASE}${path}`, opts);
  const data = await res.json();

  if (!res.ok) {
    // FastAPI returns { detail: "..." } for errors
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

// ─── Users ────────────────────────────────────────────────────────────────

export const signup = (form) => request("POST", "/users/signup", form);

export const getUserByEmail = (email) =>
  request("GET", `/users/by-email/${encodeURIComponent(email)}`);

export const getUser = (userId) => request("GET", `/users/${userId}`);

export const updatePreferences = (userId, prefs) =>
  request("PATCH", `/users/${userId}/preferences`, prefs);

// ─── Menu ─────────────────────────────────────────────────────────────────

export const listMenuItems = () => request("GET", "/menu/");

// ─── Recommendations ──────────────────────────────────────────────────────

export const getRecommendations = (userId) =>
  request("GET", `/recommendations/${userId}`);

export const getCommunityRecommendations = (userId) =>
  request("GET", `/recommendations/${userId}/community`);

// ─── Chat ─────────────────────────────────────────────────────────────────

export const sendMessage = (userId, message) =>
  request("POST", `/chat/${userId}`, { message });

export const getChatHistory = (userId) =>
  request("GET", `/chat/${userId}/history`);

export const clearHistory = (userId) =>
  request("DELETE", `/chat/${userId}/history`);

// ─── Orders ───────────────────────────────────────────────────────────────

export const placeOrder = (userId, itemId) =>
  request("POST", `/orders/${userId}`, { item_id: itemId });

export const getOrderHistory = (userId) =>
  request("GET", `/orders/${userId}`);

export const rateOrder = (userId, orderId, rating) =>
  request("POST", `/orders/${userId}/${orderId}/rate`, { rating });
