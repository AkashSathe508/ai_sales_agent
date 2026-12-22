import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";

export const ACCENT_PRESETS = ["indigo", "blue", "emerald", "violet", "rose"];

const ThemeContext = createContext({
  theme: "dark",
  resolvedTheme: "dark",
  accent: "indigo",
  setTheme: () => null,
  setAccent: () => null,
  toggleTheme: () => null,
  isDark: true,
});

function resolveMode(mode) {
  if (mode === "system" && typeof window !== "undefined" && window.matchMedia) {
    return window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";
  }
  return mode === "light" ? "light" : "dark";
}

export function ThemeProvider({
  children,
  defaultTheme = "dark",
  storageKey = "salespilot-theme",
  accentStorageKey = "salespilot-accent",
}) {
  const [theme, setTheme] = useState(() => {
    try {
      const stored =
        localStorage.getItem(storageKey) || localStorage.getItem("nexus-theme");
      if (stored && ["light", "dark", "system"].includes(stored)) return stored;
    } catch {
      // Storage unavailable
    }
    return defaultTheme;
  });

  const [accent, setAccent] = useState(() => {
    try {
      const storedAccent = localStorage.getItem(accentStorageKey);
      if (storedAccent && ACCENT_PRESETS.includes(storedAccent))
        return storedAccent;
    } catch {
      // Storage unavailable
    }
    return "indigo";
  });

  const [resolvedTheme, setResolvedTheme] = useState(() => resolveMode(theme));

  useEffect(() => {
    const root = window.document.documentElement;
    const apply = (mode) => {
      const actual = resolveMode(mode);
      setResolvedTheme(actual);
      root.classList.remove("light", "dark");
      root.classList.add(actual);
      root.setAttribute("data-theme", actual);
    };

    apply(theme);
    try {
      localStorage.setItem(storageKey, theme);
    } catch {
      // Storage unavailable
    }

    if (theme === "system" && window.matchMedia) {
      const mql = window.matchMedia("(prefers-color-scheme: dark)");
      const onChange = () => apply("system");
      mql.addEventListener?.("change", onChange);
      return () => mql.removeEventListener?.("change", onChange);
    }
    return undefined;
  }, [theme, storageKey]);

  useEffect(() => {
    const safeAccent = ACCENT_PRESETS.includes(accent) ? accent : "indigo";
    window.document.documentElement.setAttribute("data-accent", safeAccent);
    try {
      localStorage.setItem(accentStorageKey, safeAccent);
    } catch {
      // Storage unavailable
    }
  }, [accent, accentStorageKey]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const currentActual = resolveMode(prev);
      return currentActual === "dark" ? "light" : "dark";
    });
  }, []);

  const isDark = resolvedTheme === "dark";

  return (
    <ThemeContext.Provider
      value={{
        theme,
        resolvedTheme,
        accent,
        setTheme,
        setAccent,
        toggleTheme,
        isDark,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}
