"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, Paginated } from "@/lib/api";
import { Badge, Button, Card, EmptyState, ErrorBanner, LoadingState } from "@/components/ui";

interface ApprovalRow {
  id: string;
  approval_type: string;
  resource_type: string;
  resource_id: string;
  title: string;
  description: string;
  requested_by: string;
  status: string;
}

export default function ApprovalsPage() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["approvals"],
    queryFn: () => apiFetch<Paginated<ApprovalRow>>("/api/v1/approvals"),
  });

  const decideMut = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: string }) =>
      apiFetch(`/api/v1/approvals/${id}/decision`, {
        method: "POST",
        body: JSON.stringify({ decision, reason: "Reviewed in Approval Center" }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["approvals"] }),
  });

  if (isLoading) return <LoadingState />;
  if (error) return <ErrorBanner error={error} />;
  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Approval Center</h1>
        <p className="text-xs text-muted-foreground">
          Mandatory human supervision gates for untrusted domains, unclear licenses, code execution, and dataset publishing.
        </p>
      </div>
      {items.length === 0 ? (
        <EmptyState title="No approvals queued" description="All pending human decisions will appear here." />
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <Card key={a.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div className="max-w-2xl">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{a.title}</span>
                  <Badge>{a.approval_type}</Badge>
                  <Badge variant={a.status === "approved" ? "success" : a.status === "pending" ? "warning" : "danger"}>
                    {a.status}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{a.description}</p>
              </div>
              {a.status === "pending" && (
                <div className="flex gap-2">
                  <Button onClick={() => decideMut.mutate({ id: a.id, decision: "approve" })}>Approve</Button>
                  <Button variant="outline" onClick={() => decideMut.mutate({ id: a.id, decision: "quarantine" })}>
                    Quarantine
                  </Button>
                  <Button variant="danger" onClick={() => decideMut.mutate({ id: a.id, decision: "reject" })}>
                    Reject
                  </Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
