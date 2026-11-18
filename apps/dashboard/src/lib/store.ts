"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface DashboardState {
  theme: "light" | "dark";
  accessToken: string | null;
  apiKey: string | null;
  sidebarCollapsed: boolean;
  setTheme: (theme: "light" | "dark") => void;
  toggleTheme: () => void;
  setAccessToken: (token: string | null) => void;
  setApiKey: (key: string | null) => void;
  toggleSidebar: () => void;
  clearAuth: () => void;
}

export const useDashboardStore = create<DashboardState>()(
  persist(
    (set) => ({
      theme: "light",
      accessToken: null,
      apiKey: null,
      sidebarCollapsed: false,
      setTheme: (theme) => set({ theme }),
      toggleTheme: () => set((s) => ({ theme: s.theme === "light" ? "dark" : "light" })),
      setAccessToken: (accessToken) => set({ accessToken }),
      setApiKey: (apiKey) => set({ apiKey }),
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
      clearAuth: () => set({ accessToken: null, apiKey: null }),
    }),
    { name: "jx-research-dashboard-store" }
  )
);
