import React from "react";
import { BrowserRouter, useLocation } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "@/context/ThemeContext";
import { ToastProvider } from "@/context/ToastContext";
import { AuthProvider } from "@/context/AuthContext";
import { AppRoutes } from "@/routes";
import {
  AppBackground,
  resolveBackgroundVariant,
} from "@/components/AppBackground/AppBackground";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 60 * 1000,
    },
  },
});

function RouteAwareBackground() {
  const { pathname } = useLocation();
  const variant = resolveBackgroundVariant(pathname);
  return <AppBackground variant={variant} />;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider defaultTheme="dark" storageKey="salespilot-theme">
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <RouteAwareBackground />
              <div className="relative" style={{ zIndex: "var(--z-base)" }}>
                <AppRoutes />
              </div>
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
