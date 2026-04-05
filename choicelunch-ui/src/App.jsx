/**
 * App.jsx — root component.
 *
 * Manages:
 *   - user session (stored in localStorage so it survives a page refresh)
 *   - routing between pages
 *   - passing user + auth callbacks down to pages
 */

import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Navbar        from "./components/Navbar";
import SignupPage    from "./pages/SignupPage";
import LoginPage     from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import ChatPage      from "./pages/ChatPage";
import MenuPage      from "./pages/MenuPage";
import OrdersPage    from "./pages/OrdersPage";
import { getUser }   from "./api/api";

import "./index.css";

const STORAGE_KEY = "choicelunch_user";

export default function App() {
  // Load user from localStorage on first render so session survives page refresh
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  // Re-fetch fresh profile from the server on every startup so stale
  // localStorage data (e.g. old allergens) is replaced immediately.
  useEffect(() => {
    if (!user?.user_id) return;
    getUser(user.user_id)
      .then(fresh => {
        setUser(fresh);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(fresh));
      })
      .catch(() => {}); // silently ignore — stale data is still usable
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function handleLogin(userData) {
    setUser(userData);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(userData));
  }

  function handleLogout() {
    setUser(null);
    localStorage.removeItem(STORAGE_KEY);
  }

  // Call this after any preference update so the UI reflects the change immediately.
  async function refreshUser() {
    if (!user?.user_id) return;
    try {
      const fresh = await getUser(user.user_id);
      setUser(fresh);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(fresh));
    } catch { /* ignore */ }
  }

  // Wrap protected pages — redirect to /login if not authenticated
  function Protected({ children }) {
    return user ? children : <Navigate to="/login" replace />;
  }

  return (
    <BrowserRouter>
      <Navbar user={user} onLogout={handleLogout} />

      <Routes>
        {/* Public */}
        <Route path="/signup" element={<SignupPage onLogin={handleLogin} />} />
        <Route path="/login"  element={<LoginPage  onLogin={handleLogin} />} />

        {/* Protected */}
        <Route path="/dashboard" element={<Protected><DashboardPage user={user} onRefresh={refreshUser} /></Protected>} />
        <Route path="/chat"      element={<Protected><ChatPage      user={user} onRefresh={refreshUser} /></Protected>} />
        <Route path="/menu"      element={<Protected><MenuPage      user={user} onRefresh={refreshUser} /></Protected>} />
        <Route path="/orders"    element={<Protected><OrdersPage    user={user} /></Protected>} />

        {/* Catch-all */}
        <Route path="*" element={<Navigate to={user ? "/dashboard" : "/login"} replace />} />
      </Routes>
    </BrowserRouter>
  );
}
