"use client";

import { useQuery } from "@tanstack/react-query";
import { AnalyticsSnapshot, apiFetch } from "@/lib/api";
import { ErrorBanner, LoadingState, StatCard } from "@/components/ui";

export default function CostPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics"],
    queryFn: () => apiFetch<AnalyticsSnapshot>("/api/v1/analytics"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Cost Management</h1>
        <p className="text-xs text-muted-foreground">Hybrid cloud (Gemini) vs local (Ollama/vLLM) token routing economics.</p>
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <StatCard label="Estimated Cloud Spend" value={`$${data.estimated_cost_usd.toFixed(4)}`} />
        <StatCard label="Gemini Tokens" value={data.gemini_tokens.toLocaleString()} />
        <StatCard label="Local Model Tokens (Free)" value={data.local_tokens.toLocaleString()} />
      </div>
    </div>
  );
}
