// Shared API client for the FastAPI backend.
//
// NEXT_PUBLIC_API_URL is empty by default: requests go to the same
// origin and Next.js rewrites /api/* and /auth/* to the backend
// (see next.config.ts), so the session cookie is first-party.
// If NEXT_PUBLIC_API_URL is set, requests go there directly and must
// use credentials: "include" (backend CORS must allow this origin).
export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");

export interface Project {
  projectId: string;
  name: string;
}

export interface MeResponse {
  email: string;
  projects: Project[];
}

export type JobStatusValue =
  | "running"
  | "done"
  | "failed"
  | "expired";

export interface JobResponse {
  status: JobStatusValue;
  progress: string[];
  error: string | null;
  download_ready: boolean;
}

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE}${path}`, { credentials: "include", ...init });
}

export async function fetchMe(): Promise<MeResponse | null> {
  const res = await apiFetch("/api/me");
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`Could not load account (${res.status})`);
  return (await res.json()) as MeResponse;
}

export async function createProject(name: string): Promise<{ projectId: string; name: string; billing_linked: boolean }> {
  const res = await apiFetch("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not create project (${res.status})`);
  }
  return (await res.json()) as { projectId: string; name: string; billing_linked: boolean };
}

export async function startJob(projectId: string): Promise<string> {
  const res = await apiFetch("/api/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_id: projectId }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not start extraction (${res.status})`);
  }
  const data = (await res.json()) as { job_id: string };
  return data.job_id;
}

export async function fetchJob(jobId: string): Promise<JobResponse> {
  const res = await apiFetch(`/api/jobs/${jobId}`);
  if (!res.ok) throw new Error(`Could not load job (${res.status})`);
  return (await res.json()) as JobResponse;
}

export function loginUrl(): string {
  return `${API_BASE}/auth/login`;
}

export async function fetchAccessStatus(): Promise<boolean> {
  const res = await apiFetch("/api/access/status");
  if (!res.ok) return false;
  return ((await res.json()) as { has_access: boolean }).has_access;
}

export async function verifyAccessKey(key: string): Promise<void> {
  const res = await apiFetch("/api/access/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Wrong key (${res.status})`);
  }
}

export interface AdminKey {
  code: string;
  used: boolean;
  expires_in_seconds: number;
  expired: boolean;
}

export async function grantAdminExtractAccess(): Promise<void> {
  const res = await apiFetch("/api/admin-extract/grant", { method: "POST" });
  if (!res.ok) throw new Error(`Could not open admin extraction (${res.status})`);
}

export async function adminLogin(username: string, password: string): Promise<void> {
  const res = await apiFetch("/api/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Wrong username or password (${res.status})`);
  }
}

export async function fetchAdminStatus(): Promise<boolean> {
  const res = await apiFetch("/api/admin/status");
  if (!res.ok) return false;
  return ((await res.json()) as { logged_in: boolean }).logged_in;
}

export async function adminLogout(): Promise<void> {
  await apiFetch("/api/admin/logout", { method: "POST" });
}

export async function generateAdminKey(): Promise<AdminKey> {
  const res = await apiFetch("/api/admin/keys", { method: "POST" });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not generate key (${res.status})`);
  }
  const data = (await res.json()) as { code: string; expires_in_seconds: number };
  return { code: data.code, used: false, expires_in_seconds: data.expires_in_seconds, expired: false };
}

export async function listAdminKeys(): Promise<AdminKey[]> {
  const res = await apiFetch("/api/admin/keys");
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Could not list keys (${res.status})`);
  }
  return ((await res.json()) as { keys: AdminKey[] }).keys;
}

export async function revokeAdminKey(code: string): Promise<void> {
  const res = await apiFetch(`/api/admin/keys/${encodeURIComponent(code)}/revoke`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Could not revoke key (${res.status})`);
}

export function logoutUrl(): string {
  return `${API_BASE}/auth/logout`;
}

export function downloadUrl(jobId: string): string {
  return `${API_BASE}/api/download/${jobId}`;
}
