import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { TOKEN_STORAGE_KEY } from "../api/client";
import { authService } from "../services/authService";

const AuthContext = createContext(null);

export function getRoleDashboardPath(role) {
  switch (role) {
    case "customer":
      return "/customer/dashboard";
    case "vendor":
      return "/vendor/dashboard";
    case "admin":
      return "/admin/dashboard";
    default:
      return "/";
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY));
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)));

  const clearSession = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const hydrateUser = useCallback(async () => {
    const storedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!storedToken) {
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const currentUser = await authService.getMe();
      setToken(storedToken);
      setUser(currentUser);
    } catch {
      clearSession();
    } finally {
      setIsLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    hydrateUser();
  }, [hydrateUser]);

  useEffect(() => {
    const handleUnauthorized = () => {
      clearSession();
    };
    window.addEventListener("tagvb:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("tagvb:unauthorized", handleUnauthorized);
  }, [clearSession]);

  const persistAuthResult = useCallback((authResponse) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, authResponse.access_token);
    setToken(authResponse.access_token);
    setUser(authResponse.user);
    return authResponse.user;
  }, []);

  const login = useCallback(
    async (credentials) => {
      const data = await authService.login(credentials);
      return persistAuthResult(data);
    },
    [persistAuthResult]
  );

  const registerCustomer = useCallback(
    async (payload) => {
      const data = await authService.registerCustomer(payload);
      return persistAuthResult(data);
    },
    [persistAuthResult]
  );

  const registerVendor = useCallback(
    async (payload) => {
      const data = await authService.registerVendor(payload);
      return persistAuthResult(data);
    },
    [persistAuthResult]
  );

  const updateProfile = useCallback(async (payload) => {
    const updatedUser = await authService.updateMe(payload);
    setUser(updatedUser);
    return updatedUser;
  }, []);

  const logout = useCallback(() => {
    clearSession();
  }, [clearSession]);

  const value = useMemo(
    () => ({
      token,
      user,
      isAuthenticated: Boolean(token && user),
      isLoading,
      login,
      registerCustomer,
      registerVendor,
      updateProfile,
      refreshProfile: hydrateUser,
      logout,
      getRoleDashboardPath,
    }),
    [
      token,
      user,
      isLoading,
      login,
      registerCustomer,
      registerVendor,
      updateProfile,
      hydrateUser,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
