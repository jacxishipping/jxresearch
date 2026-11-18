"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, ErrorBanner, LoadingState } from "@/components/ui";

interface Agent {
  id: string;
  slug: string;
  name: string;
  role: string;
  domain_code: string | null;
  status: string;
  model_provider: string;
  model_name: string;
  tasks_completed: number;
  tasks_failed: number;
  tokens_used: number;
  quality_score: number;
  current_assignment: string | null;
}

export default function AgentsPage() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["agents"],
    queryFn: () => apiFetch<Agent[]>("/api/v1/agents"),
  });

  const toggleMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/api/v1/agents/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agents"] }),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">AI Agents</h1>
        <p className="text-xs text-muted-foreground">14 specialized domain research agents and 6 supporting agents.</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {(data || []).map((a) => (
          <Card key={a.id} className="p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{a.name}</span>
                  {a.domain_code && <Badge>Domain {a.domain_code}</Badge>}
                  <Badge variant={a.status === "active" ? "success" : a.status === "paused" ? "warning" : "muted"}>
                    {a.status}
                  </Badge>
                </div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {a.model_provider} ({a.model_name}) · {a.tasks_completed} done / {a.tasks_failed} failed · Score {a.quality_score.toFixed(2)}
                </div>
              </div>
              <Button
                variant="outline"
                onClick={() => toggleMut.mutate({ id: a.id, status: a.status === "paused" ? "idle" : "paused" })}
              >
                {a.status === "paused" ? "Resume" : "Pause"}
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
