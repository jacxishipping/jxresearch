"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Card, ErrorBanner, LoadingState } from "@/components/ui";

interface HealthResp {
  status: string;
  database: { connected: boolean };
  cache: { connected: boolean };
  orchestrator: { mode: string; temporal_address: string };
  providers: Array<{ provider: string; configured: boolean; healthy: boolean; model: string; detail: string }>;
}

export default function MonitoringPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["system-health"],
    queryFn: () => apiFetch<HealthResp>("/api/v1/system/health"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <h1 className="text-xl font-semibold">System Monitoring</h1>
        <Badge variant={data.status === "healthy" ? "success" : "danger"}>{data.status}</Badge>
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="p-4">
          <div className="text-xs text-muted-foreground">PostgreSQL + pgvector</div>
          <div className="mt-1 font-semibold">{data.database.connected ? "Connected" : "Disconnected"}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-muted-foreground">Redis Coordination</div>
          <div className="mt-1 font-semibold">{data.cache.connected ? "Connected" : "Disconnected"}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-muted-foreground">Orchestrator</div>
          <div className="mt-1 font-semibold">{data.orchestrator.mode} ({data.orchestrator.temporal_address})</div>
        </Card>
      </div>
      <Card className="p-4">
        <h2 className="mb-3 text-sm font-semibold">Model Router Providers</h2>
        <div className="space-y-2">
          {data.providers.map((p) => (
            <div key={p.provider} className="flex items-center justify-between border-b border-border pb-2 text-xs last:border-0">
              <span className="font-medium">{p.provider} ({p.model || "unset"})</span>
              <Badge variant={p.healthy ? "success" : p.configured ? "danger" : "muted"}>
                {p.healthy ? "healthy" : p.configured ? "unreachable" : "unconfigured"} · {p.detail}
              </Badge>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
