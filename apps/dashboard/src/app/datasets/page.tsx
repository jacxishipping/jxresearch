"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface DatasetRow {
  id: string;
  name: string;
  version: string;
  dataset_kind: string;
  status: string;
  item_count: number;
  checksum_sha256: string | null;
  export_uri_jsonl: string | null;
  export_uri_parquet: string | null;
}

export default function DatasetsPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [kind, setKind] = useState("instruction_dataset");

  const { data, isLoading, error } = useQuery({
    queryKey: ["datasets"],
    queryFn: () => apiFetch<Paginated<DatasetRow>>("/api/v1/datasets"),
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch("/api/v1/datasets", {
        method: "POST",
        body: JSON.stringify({ name, dataset_kind: kind, version: "1.0.0" }),
      }),
    onSuccess: () => {
      setName("");
      qc.invalidateQueries({ queryKey: ["datasets"] });
    },
  });

  const opMut = useMutation({
    mutationFn: ({ id, op }: { id: string; op: "validate" | "publish" }) =>
      apiFetch(`/api/v1/datasets/${id}/${op}`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["datasets"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Training Datasets</h1>
          <p className="text-xs text-muted-foreground">License-pure JSONL + Parquet dataset builds for JXAI.</p>
        </div>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (name.trim().length >= 3) createMut.mutate();
          }}
        >
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Dataset name..." className="rounded-md border border-border bg-card px-3 py-1.5 text-sm" />
          <select value={kind} onChange={(e) => setKind(e.target.value)} className="rounded-md border border-border bg-card px-3 py-1.5 text-sm">
            <option value="instruction_dataset">Instruction Dataset</option>
            <option value="knowledge_corpus">Knowledge Corpus</option>
          </select>
          <Button type="submit">Build Dataset</Button>
        </form>
      </div>

      {opMut.error && <ErrorBanner error={opMut.error} />}
      {isLoading && <LoadingState />}
      {error && <ErrorBanner error={error} />}
      {data && data.items.length === 0 && (
        <EmptyState title="No datasets built" description="Create a dataset from approved training_eligible examples." />
      )}
      {data && data.items.length > 0 && (
        <div className="space-y-3">
          {data.items.map((d) => (
            <Card key={d.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{d.name} v{d.version}</span>
                  <Badge>{d.dataset_kind}</Badge>
                  <Badge variant={d.status === "published" ? "success" : "warning"}>{d.status}</Badge>
                </div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {d.item_count} items {d.checksum_sha256 ? `· SHA256 ${d.checksum_sha256.slice(0, 12)}...` : ""}
                </div>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => opMut.mutate({ id: d.id, op: "validate" })}>Validate</Button>
                <Button onClick={() => opMut.mutate({ id: d.id, op: "publish" })}>Publish</Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
