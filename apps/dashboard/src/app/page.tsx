"use client";

import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AnalyticsSnapshot, apiFetch } from "@/lib/api";
import { Card, ErrorBanner, LoadingState, StatCard } from "@/components/ui";

export default function OverviewPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics"],
    queryFn: () => apiFetch<AnalyticsSnapshot>("/api/v1/analytics"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  if (!data) return null;

  const chartData = [
    { name: "Sources", count: data.total_sources },
    { name: "Docs", count: data.documents_collected },
    { name: "Chunks", count: data.knowledge_chunks },
    { name: "Embeddings", count: data.embeddings },
    { name: "Examples", count: data.training_examples },
    { name: "Code", count: data.code_examples },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Overview</h1>
        <p className="text-xs text-muted-foreground">
          Live research telemetry across Domains A–P, hybrid model routing, and JXAI dataset pipelines.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Total Sources" value={data.total_sources} sublabel={`${data.approved_sources} approved`} />
        <StatCard label="Documents Collected" value={data.documents_collected} sublabel={`${data.knowledge_chunks} chunks`} />
        <StatCard label="Technologies Tracked" value={data.technology_categories} sublabel="Domains A–P" />
        <StatCard label="Training Examples" value={data.training_examples} sublabel={`${data.embeddings} embeddings`} />
        <StatCard label="Pending Approvals" value={data.pending_approvals} sublabel="Human gate queue" />
        <StatCard label="Jobs Running / Failed" value={`${data.running_jobs} / ${data.failed_jobs}`} />
        <StatCard label="Gemini Tokens" value={data.gemini_tokens.toLocaleString()} sublabel={`Local: ${data.local_tokens.toLocaleString()}`} />
        <StatCard label="Estimated Spend" value={`$${data.estimated_cost_usd.toFixed(4)}`} sublabel="Cloud + Local router" />
      </div>

      <Card className="p-5">
        <h2 className="mb-4 text-sm font-semibold">Knowledge Pipeline Volume</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <XAxis dataKey="name" fontSize={12} tickLine={false} axisLine={false} />
              <YAxis fontSize={12} tickLine={false} axisLine={false} />
              <Tooltip />
              <Bar dataKey="count" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
