"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface FindingRow {
  id: string;
  domain_code: string;
  title: string;
  summary: string;
  evidence_excerpt: string;
  source_url: string;
  verification_status: string;
  confidence_score: number;
}

export default function KnowledgePage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["findings"],
    queryFn: () => apiFetch<Paginated<FindingRow>>("/api/v1/findings"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Knowledge Library</h1>
      {items.length === 0 ? (
        <EmptyState title="No findings recorded yet" description="Run a campaign to extract verified findings." />
      ) : (
        <div className="space-y-3">
          {items.map((f) => (
            <Card key={f.id} className="p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{f.title}</span>
                <div className="flex gap-2">
                  <Badge>Domain {f.domain_code}</Badge>
                  <Badge variant={f.verification_status === "verified" ? "success" : "warning"}>
                    {f.verification_status} ({f.confidence_score.toFixed(2)})
                  </Badge>
                </div>
              </div>
              <p className="text-xs text-foreground/90">{f.summary}</p>
              <blockquote className="border-l-2 border-border pl-3 text-xs text-muted-foreground">
                {f.evidence_excerpt.slice(0, 280)}
              </blockquote>
              <div className="text-[11px] text-primary">{f.source_url}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
