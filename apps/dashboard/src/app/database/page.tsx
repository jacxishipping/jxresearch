"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface DocRow {
  id: string;
  title: string;
  canonical_url: string;
  license_spdx: string | null;
  license_category: string;
  domain_code: string | null;
  quality_score: number;
  raw_storage_uri: string;
}

export default function DatabaseExplorerPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["documents"],
    queryFn: () => apiFetch<Paginated<DocRow>>("/api/v1/documents"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Database Explorer — Preserved Documents</h1>
      {items.length === 0 ? (
        <EmptyState title="No documents stored" description="Collected raw and normalized documents appear here." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/40">
              <tr>
                <th className="p-3">Title & URL</th>
                <th className="p-3">Domain</th>
                <th className="p-3">License</th>
                <th className="p-3">Quality</th>
                <th className="p-3">Provenance URI</th>
              </tr>
            </thead>
            <tbody>
              {items.map((d) => (
                <tr key={d.id} className="border-b border-border last:border-0">
                  <td className="p-3">
                    <div className="font-medium">{d.title}</div>
                    <div className="text-muted-foreground">{d.canonical_url}</div>
                  </td>
                  <td className="p-3">{d.domain_code || "—"}</td>
                  <td className="p-3">
                    <Badge variant={d.license_category === "training_eligible" ? "success" : "warning"}>
                      {d.license_spdx || "UNKNOWN"} ({d.license_category})
                    </Badge>
                  </td>
                  <td className="p-3 tabular-nums">{d.quality_score.toFixed(2)}</td>
                  <td className="p-3 font-mono text-[11px] text-muted-foreground">{d.raw_storage_uri}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
