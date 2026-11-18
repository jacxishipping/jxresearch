"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface JobRow {
  id: string;
  stage: string;
  status: string;
  target_url: string | null;
  retry_count: number;
  error_message: string | null;
  created_at: string;
}

export default function ActivityPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["jobs"],
    queryFn: () => apiFetch<{ items: JobRow[] }>("/api/v1/jobs"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;

  const items = data?.items || [];
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Agent Activity</h1>
      {items.length === 0 ? (
        <EmptyState title="No execution jobs yet" description="Start a campaign to schedule research pipeline jobs." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/40">
              <tr>
                <th className="p-3">Stage</th>
                <th className="p-3">Status</th>
                <th className="p-3">Target URL</th>
                <th className="p-3">Retries</th>
              </tr>
            </thead>
            <tbody>
              {items.map((j) => (
                <tr key={j.id} className="border-b border-border last:border-0">
                  <td className="p-3 font-medium">{j.stage}</td>
                  <td className="p-3">
                    <Badge variant={j.status === "completed" ? "success" : j.status === "failed" ? "danger" : "warning"}>
                      {j.status}
                    </Badge>
                  </td>
                  <td className="p-3 text-muted-foreground">{j.target_url || "—"}</td>
                  <td className="p-3 tabular-nums">{j.retry_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
