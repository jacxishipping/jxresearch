"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bot,
  Compass,
  Cpu,
  Database,
  DollarSign,
  FileCheck2,
  FolderKanban,
  Globe,
  Layers,
  LayoutDashboard,
  Library,
  LogIn,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { useDashboardStore } from "@/lib/store";
import { startOidcPkceLogin } from "@/lib/auth";
import { Button } from "./ui";

export const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/campaigns", label: "Research Campaigns", icon: FolderKanban },
  { href: "/agents", label: "AI Agents", icon: Bot },
  { href: "/activity", label: "Agent Activity", icon: Activity },
  { href: "/discovery", label: "Source Discovery", icon: Compass },
  { href: "/sources", label: "Source Registry", icon: Globe },
  { href: "/technologies", label: "Technology Explorer", icon: Cpu },
  { href: "/knowledge", label: "Knowledge Library", icon: Library },
  { href: "/database", label: "Database Explorer", icon: Database },
  { href: "/search", label: "Semantic Search", icon: Search },
  { href: "/approvals", label: "Approval Center", icon: ShieldCheck },
  { href: "/datasets", label: "Training Datasets", icon: Layers },
  { href: "/evaluations", label: "Dataset Evaluation", icon: FileCheck2 },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/cost", label: "Cost Management", icon: DollarSign },
  { href: "/monitoring", label: "System Monitoring", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { theme, toggleTheme, accessToken, apiKey, clearAuth } = useDashboardStore();

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const isAuthenticated = Boolean(accessToken || apiKey);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <aside className="w-64 shrink-0 border-r border-border bg-card">
        <div className="flex h-14 items-center justify-between border-b border-border px-4">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground">
              JX
            </div>
            <div>
              <div className="text-sm font-semibold leading-none">JX Research</div>
              <div className="text-[11px] text-muted-foreground">Intelligence Engine</div>
            </div>
          </div>
        </div>
        <nav className="space-y-0.5 p-2">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition ${
                  active
                    ? "bg-primary/10 text-primary"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex h-14 items-center justify-between border-b border-border bg-card px-6">
          <div className="text-xs font-medium text-muted-foreground">
            JXAI Autonomous Technology Research & Dataset Platform
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            </Button>
            {isAuthenticated ? (
              <Button variant="outline" onClick={clearAuth}>
                Sign out
              </Button>
            ) : (
              <Button
                onClick={() => {
                  startOidcPkceLogin().catch((err) => alert(err.message));
                }}
              >
                <LogIn className="h-3.5 w-3.5" />
                OIDC Sign In
              </Button>
            )}
          </div>
        </header>
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
