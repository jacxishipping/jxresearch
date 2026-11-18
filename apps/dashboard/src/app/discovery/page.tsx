"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { Button, Card, ErrorBanner } from "@/components/ui";

export default function DiscoveryPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [connectorType, setConnectorType] = useState("http");
  const [licenseHint, setLicenseHint] = useState("");
  const [createdMsg, setCreatedMsg] = useState<string | null>(null);

  const mut = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; approval_status: string }>("/api/v1/sources", {
        method: "POST",
        body: JSON.stringify({
          name,
          base_url: baseUrl,
          connector_type: connectorType,
          trust_tier: "untrusted",
          license_hint: licenseHint || null,
        }),
      }),
    onSuccess: (res) => {
      setCreatedMsg(`Registered source ${res.id} (status: ${res.approval_status}).`);
      setName("");
      setBaseUrl("");
      qc.invalidateQueries({ queryKey: ["sources"] });
      qc.invalidateQueries({ queryKey: ["approvals"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Source Discovery</h1>
        <p className="text-xs text-muted-foreground">
          Submit new candidate domains. Untrusted domains automatically enter the Approval Center.
        </p>
      </div>
      {mut.error && <ErrorBanner error={mut.error} />}
      {createdMsg && <Card className="p-3 text-xs text-emerald-600">{createdMsg}</Card>}
      <Card className="max-w-xl p-5">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate();
          }}
        >
          <div>
            <label className="block text-xs font-medium">Source Name</label>
            <input required value={name} onChange={(e) => setName(e.target.value)} className="mt-1 w-full rounded-md border border-border bg-background px-3 py-1.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium">Canonical Base URL</label>
            <input required type="url" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://..." className="mt-1 w-full rounded-md border border-border bg-background px-3 py-1.5 text-sm" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium">Connector</label>
              <select value={connectorType} onChange={(e) => setConnectorType(e.target.value)} className="mt-1 w-full rounded-md border border-border bg-background px-3 py-1.5 text-sm">
                <option value="http">Direct HTTP</option>
                <option value="firecrawl">Firecrawl</option>
                <option value="github">GitHub</option>
                <option value="rss">RSS / Atom</option>
                <option value="arxiv">arXiv</option>
                <option value="playwright">Playwright</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium">SPDX License Hint</label>
              <input value={licenseHint} onChange={(e) => setLicenseHint(e.target.value)} placeholder="MIT / Apache-2.0" className="mt-1 w-full rounded-md border border-border bg-background px-3 py-1.5 text-sm" />
            </div>
          </div>
          <Button type="submit" disabled={mut.isPending}>Submit for Approval</Button>
        </form>
      </Card>
    </div>
  );
}
