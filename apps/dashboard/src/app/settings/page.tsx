"use client";

import { useState } from "react";
import { useDashboardStore } from "@/lib/store";
import { Button, Card } from "@/components/ui";

export default function SettingsPage() {
  const { apiKey, setApiKey, theme, setTheme } = useDashboardStore();
  const [draftKey, setDraftKey] = useState(apiKey || "");

  return (
    <div className="space-y-6 max-w-xl">
      <h1 className="text-xl font-semibold">Settings</h1>
      <Card className="p-5 space-y-4">
        <div>
          <label className="block text-xs font-medium">Theme Mode</label>
          <div className="mt-2 flex gap-2">
            <Button variant={theme === "light" ? "primary" : "outline"} onClick={() => setTheme("light")}>Light</Button>
            <Button variant={theme === "dark" ? "primary" : "outline"} onClick={() => setTheme("dark")}>Dark</Button>
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium">Service X-API-Key (optional when using OIDC Sign In)</label>
          <div className="mt-1 flex gap-2">
            <input
              type="password"
              value={draftKey}
              onChange={(e) => setDraftKey(e.target.value)}
              placeholder="jxr_..."
              className="flex-1 rounded-md border border-border bg-background px-3 py-1.5 text-sm"
            />
            <Button onClick={() => setApiKey(draftKey.trim() || null)}>Save Key</Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
