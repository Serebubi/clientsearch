/** Типизированный клиент к /api backend'а.
 *
 * Все методы возвращают JSON. Базовый URL — относительный '/api',
 * в dev проксируется через Vite (см. vite.config.ts), в prod через Caddy.
 */

export const API_BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PATCH", body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};

export type LeadStatus =
  | "найден"
  | "подходит"
  | "написали"
  | "ответил"
  | "нужен демо-сайт"
  | "клиент"
  | "отказ";

export interface Lead {
  id: number;
  source: string;
  name: string;
  niche: string | null;
  city: string | null;
  address: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  social_links: Record<string, string>;
  rating: number | null;
  reviews_count: number | null;
  status: LeadStatus;
  fit_score: number | null;
  fit_reason: string | null;
  created_at: string;
  updated_at: string;
}

// ---- Search ----
export interface Place {
  source: string;
  external_id: string | null;
  name: string;
  niche: string | null;
  city: string | null;
  address: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  social_links: Record<string, string>;
  rating: number | null;
  reviews_count: number | null;
  description: string | null;
  has_website: boolean;
  has_social_only: boolean;
  has_contact: boolean;
  lat: number | null;
  lon: number | null;
}

export interface SearchResponse {
  city: string;
  niche: string;
  source: string;
  count: number;
  results: Place[];
}

export async function searchPlaces(params: {
  niche: string;
  city: string;
  source?: string;
  limit?: number;
  has_website?: boolean | null;
  has_social_only?: boolean | null;
  has_contact?: boolean | null;
}): Promise<SearchResponse> {
  return api.post<SearchResponse>("/search", {
    niche: params.niche,
    city: params.city,
    source: params.source ?? "osm",
    limit: params.limit ?? 50,
    has_website: params.has_website ?? null,
    has_social_only: params.has_social_only ?? null,
    has_contact: params.has_contact ?? null,
  });
}

// ---- Leads ----
export interface LeadList {
  items: Lead[];
  total: number;
}

export async function listLeads(params: {
  status?: LeadStatus | null;
  city?: string | null;
  has_website?: boolean | null;
  has_contact?: boolean | null;
  min_score?: number | null;
  exclude_suppressed?: boolean | null;
  limit?: number;
  offset?: number;
} = {}): Promise<LeadList> {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.city) qs.set("city", params.city);
  if (params.has_website !== null && params.has_website !== undefined)
    qs.set("has_website", String(params.has_website));
  if (params.has_contact !== null && params.has_contact !== undefined)
    qs.set("has_contact", String(params.has_contact));
  if (params.min_score !== null && params.min_score !== undefined)
    qs.set("min_score", String(params.min_score));
  if (params.exclude_suppressed) qs.set("exclude_suppressed", "true");
  if (params.limit) qs.set("limit", String(params.limit));
  if (params.offset) qs.set("offset", String(params.offset));
  const q = qs.toString();
  return api.get<LeadList>(`/leads${q ? "?" + q : ""}`);
}

export async function addLead(place: Place): Promise<{ lead: Lead; created: boolean }> {
  return api.post<{ lead: Lead; created: boolean }>("/leads", {
    source: place.source,
    external_id: place.external_id,
    name: place.name,
    niche: place.niche,
    city: place.city,
    address: place.address,
    phone: place.phone,
    email: place.email,
    website: place.website,
    social_links: place.social_links,
    rating: place.rating,
    reviews_count: place.reviews_count,
    description: place.description,
  });
}

export async function updateLeadStatus(
  leadId: number,
  status: LeadStatus,
  note?: string,
): Promise<Lead> {
  return api.patch<Lead>(`/leads/${leadId}/status`, { status, note });
}

export async function deleteLead(leadId: number): Promise<void> {
  await api.delete<void>(`/leads/${leadId}`);
}

// ---- Website audit ----
export interface WebsiteAudit {
  id: number;
  lead_id: number;
  resolved: boolean;
  http_status: number | null;
  final_url: string | null;
  redirects_to_social: boolean;
  is_parked: boolean;
  https_ok: boolean;
  generator: string | null;
  viewport_present: boolean;
  copyright_year: number | null;
  lighthouse_perf: number | null;
  lighthouse_a11y: number | null;
  category: AuditCategory;
  notes: string | null;
  audited_at: string;
}

export type AuditCategory =
  | "no_site"
  | "dead"
  | "parked"
  | "social_only"
  | "outdated"
  | "ok";

export interface AuditResponse {
  audit: WebsiteAudit;
  category: AuditCategory;
  message: string;
}

export async function auditLead(
  leadId: number,
  includePagespeed = false,
): Promise<AuditResponse> {
  return api.post<AuditResponse>(
    `/leads/${leadId}/audit?include_pagespeed=${includePagespeed}`,
    {},
  );
}

export async function getLatestAudit(
  leadId: number,
): Promise<WebsiteAudit | null> {
  const res = await fetch(`${API_BASE}/leads/${leadId}/audit`);
  if (res.status === 204) return null;
  return (await res.json()) as WebsiteAudit;
}

export async function scoreLead(leadId: number, useLlm = true): Promise<Lead> {
  return api.post<Lead>(`/leads/${leadId}/score?use_llm=${useLlm}`, {});
}

export interface Stats {
  by_status: Record<string, number>;
  by_tier: { hot: number; warm: number; cold: number; unscored: number };
  total: number;
  today_leads: number;
  today_drafts: number;
  daily_cap: number;
  suppressed: number;
}

export async function getStats(): Promise<Stats> {
  return api.get<Stats>("/leads/stats");
}

export async function bulkScore(
  useLlm = false,
  limit = 20,
): Promise<{ scored: number; errors: number }> {
  return api.post<{ scored: number; errors: number }>(
    `/leads/bulk-score?use_llm=${useLlm}&limit=${limit}`,
    {},
  );
}

export async function suppressLead(
  leadId: number,
  reason = "manual",
): Promise<{ suppressed: number; values: string[] }> {
  return api.post<{ suppressed: number; values: string[] }>(
    `/leads/${leadId}/suppress?reason=${encodeURIComponent(reason)}`,
    {},
  );
}

// ---- Outreach ----
export type OutreachChannel = "telegram" | "whatsapp" | "phone" | "email";

export const CHANNEL_LABELS: Record<OutreachChannel, string> = {
  telegram: "Telegram",
  whatsapp: "WhatsApp",
  phone: "Телефон (сценарий)",
  email: "Email",
};

export interface OutreachDraft {
  draft_id: number;
  channel: OutreachChannel;
  content: string;
  model: string | null;
}

export async function generateOutreachDraft(
  leadId: number,
  channel: OutreachChannel,
  extraContext?: string,
): Promise<OutreachDraft> {
  return api.post<OutreachDraft>("/outreach/draft", {
    lead_id: leadId,
    channel,
    extra_context: extraContext || null,
  });
}

export const AUDIT_CATEGORY_LABEL: Record<AuditCategory, string> = {
  no_site: "нет сайта",
  dead: "мёртвый",
  parked: "припаркован",
  social_only: "только соцсети",
  outdated: "устаревший",
  ok: "рабочий",
};

export const LEAD_STATUSES: LeadStatus[] = [
  "найден",
  "подходит",
  "написали",
  "ответил",
  "нужен демо-сайт",
  "клиент",
  "отказ",
];
