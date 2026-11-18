"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface EvalRow {
  id: string;
  dataset_id: string;
  evaluator: string;
  overall_score: number;
  passed: boolean;
  notes: string;
  metrics_json: Record<string, unknown>;
}

export default function EvaluationsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["evaluations"],
    queryFn: () => apiFetch<EvalRow[]>("/api/v1/evaluations"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  const items = data || [];

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Dataset Evaluation</h1>
      {items.length === 0 ? (
        <EmptyState title="No evaluations run" description="Validate a dataset to generate automated quality and license checks." />
      ) : (
        <div className="space-y-3">
          {items.map((ev) => (
            <Card key={ev.id} className="p-4">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{ev.evaluator} · Dataset {ev.dataset_id.slice(0, 8)}</span>
                <Badge variant={ev.passed ? "success" : "danger"}>{ev.passed ? "PASSED" : "FAILED"} ({ev.overall_score.toFixed(2)})</Badge>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{ev.notes}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
