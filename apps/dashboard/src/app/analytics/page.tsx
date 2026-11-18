"use client";

import { useQuery } from "@tanstack/react-query";
import { AnalyticsSnapshot, apiFetch } from "@/lib/api";
import { ErrorBanner, LoadingState, StatCard } from "@/components/ui";

export default function AnalyticsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics"],
    queryFn: () => apiFetch<AnalyticsSnapshot>("/api/v1/analytics"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Analytics</h1>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Approved Sources" value={`${data.approved_sources} / ${data.total_sources}`} />
        <StatCard label="Code Examples" value={data.code_examples} />
        <StatCard label="Knowledge Chunks" value={data.knowledge_chunks} />
        <StatCard label="Vector Embeddings" value={data.embeddings} />
      </div>
    </div>
  );
}
