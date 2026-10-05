/**
 * BillBuster API client
 * All calls go through this module so auth headers are handled centrally.
 */

export const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }

  // 204 No Content
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export async function register(email: string, password: string): Promise<TokenResponse> {
  return request("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  return request("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

// ---------------------------------------------------------------------------
// Subscriptions
// ---------------------------------------------------------------------------

export interface Subscription {
  id: string;
  merchant_name: string;
  merchant_raw: string;
  category: string;
  cancel_url: string | null;
  amount_baseline: string;
  billing_cycle_days: number;
  next_billing_date: string | null;
  last_billed_date: string | null;
  is_trial: boolean;
  trial_end_date: string | null;
  kill_switch_status: "green" | "yellow" | "red";
}

export async function getSubscriptions(): Promise<Subscription[]> {
  return request("/subscriptions");
}

export async function getSubscription(id: string): Promise<Subscription> {
  return request(`/subscriptions/${id}`);
}

// ---------------------------------------------------------------------------
// Dashboard / Horizon
// ---------------------------------------------------------------------------

export interface HorizonItem {
  subscription_id: string;
  merchant_name: string;
  amount: string;
  next_billing_date: string;
  days_until_billing: number;
  kill_switch_status: "green" | "yellow" | "red";
  progress_pct: number;
}

export async function getHorizon(): Promise<HorizonItem[]> {
  return request("/dashboard/horizon");
}

// ---------------------------------------------------------------------------
// Disputes
// ---------------------------------------------------------------------------

export interface Dispute {
  id: string;
  subscription_id: string;
  transaction_id: string;
  status: string;
  draft_email_subject: string | null;
  draft_email_body: string | null;
  evidence_summary: string | null;
  created_at: string;
}

export async function getDisputes(): Promise<Dispute[]> {
  return request("/disputes");
}

export async function initiateDispute(
  subscription_id: string,
  transaction_id: string,
  additional_context?: string
): Promise<Dispute> {
  return request("/disputes/initiate", {
    method: "POST",
    body: JSON.stringify({ subscription_id, transaction_id, additional_context }),
  });
}

export async function getDispute(id: string): Promise<Dispute> {
  return request(`/disputes/${id}`);
}

export async function sendDispute(id: string): Promise<{ status: string }> {
  return request(`/disputes/${id}/send`, { method: "POST" });
}

export async function cancelDispute(id: string): Promise<void> {
  return request(`/disputes/${id}`, { method: "DELETE" });
}

// ---------------------------------------------------------------------------
// Alerts
// ---------------------------------------------------------------------------

export interface Alert {
  id: string;
  alert_type: string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  channels: string[];
  dispatched_at: string | null;
  read_at: string | null;
  created_at: string;
}

export async function getAlerts(unread_only = false): Promise<Alert[]> {
  return request(`/alerts${unread_only ? "?unread_only=true" : ""}`);
}

export async function markAlertRead(id: string): Promise<void> {
  return request(`/alerts/${id}/read`, { method: "PATCH" });
}

export async function markAlertUnread(id: string): Promise<void> {
  return request(`/alerts/${id}/unread`, { method: "PATCH" });
}

export async function getConnectionStatus(): Promise<{ plaid_connected: boolean; gmail_connected: boolean }> {
  return request("/auth/status");
}

export async function triggerSync(): Promise<{ status: string; message: string }> {
  return request("/ingestion/sync", { method: "POST" });
}

export function getGmailConnectUrl(): string {
  const token = getToken();
  return `${BASE_URL}/auth/gmail?token=${token}`;
}

export async function updatePreferences(prefs: {
  channels?: string[];
  quiet_hours_start?: number;
  quiet_hours_end?: number;
  fcm_token?: string;
}): Promise<{ status: string }> {
  return request("/alerts/preferences", {
    method: "PATCH",
    body: JSON.stringify(prefs),
  });
}
