"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface Campaign {
  id: string;
  name: string;
  description: string;
  status: string;
  duration_days: number;
  research_domains: string[];
  daily_crawl_budget: number;
  model_budget_usd: number;
  temporal_workflow_id: string | null;
}

export default function CampaignsPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");

  const { data, isLoading, error } = useQuery({
    queryKey: ["campaigns"],
    queryFn: () => apiFetch<Paginated<Campaign>>("/api/v1/campaigns"),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch<Campaign>("/api/v1/campaigns", {
        method: "POST",
        body: JSON.stringify({ name, duration_days: 30 }),
      }),
    onSuccess: () => {
      setName("");
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "start" | "pause" | "resume" | "stop" }) =>
      apiFetch(`/api/v1/campaigns/${id}/${action}`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Research Campaigns</h1>
          <p className="text-xs text-muted-foreground">Supervised 30-day+ technology research campaigns.</p>
        </div>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (name.trim().length >= 3) createMut.mutate();
          }}
        >
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="New 30-day campaign name..."
            className="rounded-md border border-border bg-card px-3 py-1.5 text-sm"
          />
          <Button type="submit" disabled={createMut.isPending}>
            Create Campaign
          </Button>
        </form>
      </div>

      {isLoading && <LoadingState />}
      {error && <ErrorBanner error={error} />}
      {data && data.items.length === 0 && (
        <EmptyState title="No campaigns created" description="Create a supervised 30-day campaign above to begin." />
      )}
      {data && data.items.length > 0 && (
        <div className="space-y-3">
          {data.items.map((c) => (
            <Card key={c.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{c.name}</span>
                  <Badge variant={c.status === "running" ? "success" : c.status === "paused" ? "warning" : "muted"}>
                    {c.status}
                  </Badge>
                </div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {c.duration_days}d · Domains: {c.research_domains.join(", ")} · Budget: ${c.model_budget_usd}
                </div>
              </div>
              <div className="flex gap-2">
                {c.status === "draft" && (
                  <Button onClick={() => actionMut.mutate({ id: c.id, action: "start" })}>Start</Button>
                )}
                {c.status === "running" && (
                  <Button variant="outline" onClick={() => actionMut.mutate({ id: c.id, action: "pause" })}>
                    Pause
                  </Button>
                )}
                {c.status === "paused" && (
                  <Button onClick={() => actionMut.mutate({ id: c.id, action: "resume" })}>Resume</Button>
                )}
                {["running", "paused"].includes(c.status) && (
                  <Button variant="danger" onClick={() => actionMut.mutate({ id: c.id, action: "stop" })}>
                    Finalize & Stop
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
