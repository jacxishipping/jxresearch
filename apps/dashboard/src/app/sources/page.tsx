"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface SourceRow {
  id: string;
  name: string;
  base_url: string;
  connector_type: string;
  trust_tier: string;
  approval_status: string;
  license_category: string;
}

export default function SourcesPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["sources"],
    queryFn: () => apiFetch<Paginated<SourceRow>>("/api/v1/sources"),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;

  const items = data?.items || [];
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Source Registry</h1>
      {items.length === 0 ? (
        <EmptyState title="No registered sources" description="Run `jx-engine seed` or submit a source in Source Discovery." />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/40">
              <tr>
                <th className="p-3">Source</th>
                <th className="p-3">Connector</th>
                <th className="p-3">Trust</th>
                <th className="p-3">Approval</th>
                <th className="p-3">License Category</th>
              </tr>
            </thead>
            <tbody>
              {items.map((s) => (
                <tr key={s.id} className="border-b border-border last:border-0">
                  <td className="p-3">
                    <div className="font-medium">{s.name}</div>
                    <div className="text-muted-foreground">{s.base_url}</div>
                  </td>
                  <td className="p-3">{s.connector_type}</td>
                  <td className="p-3">{s.trust_tier}</td>
                  <td className="p-3">
                    <Badge variant={s.approval_status === "approved" ? "success" : "warning"}>
                      {s.approval_status}
                    </Badge>
                  </td>
                  <td className="p-3">{s.license_category}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
