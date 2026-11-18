"use client";

import { useDashboardStore } from "./store";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const { accessToken, apiKey } = useDashboardStore.getState();
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  } else if (apiKey) {
    headers.set("X-API-Key", apiKey);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Backend API unreachable. Verify FastAPI is running.");
  }

  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(res.status, text || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export interface AnalyticsSnapshot {
  total_sources: number;
  approved_sources: number;
  documents_collected: number;
  technology_categories: number;
  knowledge_chunks: number;
  embeddings: number;
  training_examples: number;
  pending_approvals: number;
  running_jobs: number;
  failed_jobs: number;
  code_examples: number;
  gemini_tokens: number;
  local_tokens: number;
  estimated_cost_usd: number;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
