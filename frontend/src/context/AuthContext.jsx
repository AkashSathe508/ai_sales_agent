import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  registerAuthFailureHandler,
  setInMemoryAccessToken,
} from "@/services/api";
import { authService } from "@/services/authService";

const AuthContext = createContext({
  user: null,
  isAuthenticated: false,
  isLoading: true,
  login: async () => {},
  register: async () => {},
  logout: async () => {},
  refreshUser: async () => {},
});

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  const clearSession = useCallback(() => {
    setInMemoryAccessToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    registerAuthFailureHandler(clearSession);
    let mounted = true;
    authService
      .refresh()
      .then((res) => {
        if (!mounted) return;
        setInMemoryAccessToken(res.access_token);
        setUser(res.user);
      })
      .catch(() => {
        if (!mounted) return;
        setInMemoryAccessToken(null);
        setUser(null);
      })
      .finally(() => {
        if (mounted) setIsLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [clearSession]);

  const login = useCallback(
    async ({ email, password }) => {
      const res = await authService.login({ email, password });
      setInMemoryAccessToken(res.access_token);
      setUser(res.user);
      queryClient.clear();
      return res.user;
    },
    [queryClient],
  );

  const register = useCallback(
    async ({ email, password, full_name, organization_name }) => {
      const res = await authService.register({
        email,
        password,
        full_name,
        organization_name,
      });
      setInMemoryAccessToken(res.access_token);
      setUser(res.user);
      queryClient.clear();
      return res.user;
    },
    [queryClient],
  );

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } catch {
      // ignore network error on logout
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const refreshUser = useCallback(async () => {
    const me = await authService.getMe();
    setUser(me);
    return me;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
