"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner } from "@/components/ui";

interface Hit {
  chunk_id: string;
  document_title: string;
  source_url: string;
  domain_code: string | null;
  license_category: string;
  section_heading: string | null;
  excerpt: string;
  score: number;
}

export default function SemanticSearchPage() {
  const [query, setQuery] = useState("");
  const mut = useMutation({
    mutationFn: () =>
      apiFetch<Hit[]>("/api/v1/search", {
        method: "POST",
        body: JSON.stringify({ query, limit: 15 }),
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Semantic Search</h1>
        <p className="text-xs text-muted-foreground">Hybrid pgvector + keyword retrieval across knowledge chunks.</p>
      </div>
      <form
        className="flex max-w-2xl gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim().length >= 2) mut.mutate();
        }}
      >
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search React SSR hydration, WCAG contrast, pgvector HNSW..."
          className="flex-1 rounded-md border border-border bg-card px-3 py-1.5 text-sm"
        />
        <Button type="submit" disabled={mut.isPending}>Search</Button>
      </form>
      {mut.error && <ErrorBanner error={mut.error} />}
      {mut.data && mut.data.length === 0 && (
        <EmptyState title="No matching chunks" description="Try another query or ingest more documents." />
      )}
      {mut.data && mut.data.length > 0 && (
        <div className="space-y-3">
          {mut.data.map((h) => (
            <Card key={h.chunk_id} className="p-4 space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{h.document_title}</span>
                <Badge>Score {h.score.toFixed(3)}</Badge>
              </div>
              <p className="text-xs text-foreground/90">{h.excerpt}</p>
              <div className="text-[11px] text-muted-foreground">{h.source_url} · {h.license_category}</div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
