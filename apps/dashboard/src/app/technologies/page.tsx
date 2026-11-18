"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface Tech {
  id: string;
  slug: string;
  name: string;
  domain_code: string;
  category: string;
  status: string;
}

export default function TechnologiesPage() {
  const [domainFilter, setDomainFilter] = useState("");
  const { data, isLoading, error } = useQuery({
    queryKey: ["technologies", domainFilter],
    queryFn: () =>
      apiFetch<Paginated<Tech>>(
        `/api/v1/technologies${domainFilter ? `?domain_code=${domainFilter}` : ""}`
      ),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Technology Explorer</h1>
          <p className="text-xs text-muted-foreground">Evolving taxonomy across Domains A–P.</p>
        </div>
        <select
          value={domainFilter}
          onChange={(e) => setDomainFilter(e.target.value)}
          className="rounded-md border border-border bg-card px-3 py-1.5 text-xs"
        >
          <option value="">All Domains (A–P)</option>
          {"ABCDEFGHIJKLMNOP".split("").map((c) => (
            <option key={c} value={c}>Domain {c}</option>
          ))}
        </select>
      </div>

      {isLoading && <LoadingState />}
      {error && <ErrorBanner error={error} />}
      {data && data.items.length === 0 && (
        <EmptyState title="No technologies seeded" description="Run `jx-engine seed` to load Domains A–P." />
      )}
      {data && data.items.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.items.map((t) => (
            <Card key={t.id} className="p-3.5">
              <div className="flex items-center justify-between">
                <span className="font-medium text-sm">{t.name}</span>
                <Badge>Domain {t.domain_code}</Badge>
              </div>
              <div className="mt-1 text-xs text-muted-foreground">{t.category}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
