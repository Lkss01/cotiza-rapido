/**
 * src/hooks/useAuth.js
 * Context + hook para manejar el estado de autenticación globalmente.
 */
import { createContext, useContext, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { authApi } from "../api/client";

const AuthContext = createContext(null);

function parseJwt(token) {
  try {
    return JSON.parse(atob(token.split(".")[1]));
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const navigate = useNavigate();

  const [user, setUser] = useState(() => {
    const token = localStorage.getItem("access_token");
    return token ? parseJwt(token) : null;
  });

  const login = useCallback(async (username, password) => {
    const { data } = await authApi.login(username, password);
    localStorage.setItem("access_token", data.access);
    localStorage.setItem("refresh_token", data.refresh);
    const payload = parseJwt(data.access);
    setUser(payload);
    navigate("/");
  }, [navigate]);

  const logout = useCallback(() => {
    localStorage.clear();
    setUser(null);
    navigate("/login");
  }, [navigate]);

  return (
    <AuthContext.Provider value={{ user, login, logout, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return ctx;
}