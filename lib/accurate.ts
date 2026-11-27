import { getOAuthState, setOAuthState, OAuthState } from "./session";

const ACCOUNT_HOST = "https://account.accurate.id";

function basicAuth() {
  const id = process.env.ACCURATE_CLIENT_ID || "";
  const secret = process.env.ACCURATE_CLIENT_SECRET || "";
  if (!id || !secret) throw new Error("ACCURATE_CLIENT_ID / ACCURATE_CLIENT_SECRET belum diisi.");
  return `Basic ${Buffer.from(`${id}:${secret}`).toString("base64")}`;
}

async function parseResponse(response: Response) {
  const text = await response.text();
  let body: any;
  try { body = text ? JSON.parse(text) : null; } catch { body = text; }
  if (!response.ok) {
    const safe = typeof body === "string" ? body.slice(0, 700) : JSON.stringify(body).slice(0, 1200);
    throw new Error(`Accurate API ${response.status}: ${safe}`);
  }
  return body;
}

export async function exchangeCode(code: string, redirectUri: string): Promise<OAuthState> {
  const body = new URLSearchParams({ code, grant_type: "authorization_code", redirect_uri: redirectUri });
  const response = await fetch(`${ACCOUNT_HOST}/oauth/token`, {
    method: "POST",
    headers: { Authorization: basicAuth(), "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
    body,
    cache: "no-store"
  });
  const data = await parseResponse(response);
  return {
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    expiresAt: Date.now() + Number(data.expires_in || 1295999) * 1000,
    scope: data.scope,
    user: { name: data.user?.name, email: data.user?.email }
  };
}

async function refreshIfNeeded(state: OAuthState): Promise<OAuthState> {
  if (!state.refreshToken || !state.expiresAt || state.expiresAt - Date.now() > 24 * 60 * 60 * 1000) return state;
  const body = new URLSearchParams({ grant_type: "refresh_token", refresh_token: state.refreshToken });
  const response = await fetch(`${ACCOUNT_HOST}/oauth/token`, {
    method: "POST",
    headers: { Authorization: basicAuth(), "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
    body,
    cache: "no-store"
  });
  const data = await parseResponse(response);
  const next = {
    ...state,
    accessToken: data.access_token,
    refreshToken: data.refresh_token || state.refreshToken,
    expiresAt: Date.now() + Number(data.expires_in || 1295999) * 1000,
    scope: data.scope || state.scope
  };
  await setOAuthState(next);
  return next;
}

async function authenticatedState(requireDatabase = true) {
  let state = await getOAuthState();
  if (!state?.accessToken) throw new Error("Belum terhubung ke Accurate Online. Klik Connect Accurate Online.");
  state = await refreshIfNeeded(state);
  if (requireDatabase && (!state.host || !state.sessionId)) throw new Error("Database Accurate belum dipilih.");
  return state;
}

async function baseGet(path: string, params: Record<string, string | number | undefined> = {}) {
  const state = await authenticatedState(false);
  const url = new URL(`${ACCOUNT_HOST}${path}`);
  for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== "") url.searchParams.set(key, String(value));
  return parseResponse(await fetch(url, { headers: { Authorization: `Bearer ${state.accessToken}`, Accept: "application/json" }, cache: "no-store" }));
}

async function accurateGet(path: string, params: Record<string, string | number | undefined> = {}) {
  const state = await authenticatedState(true);
  const url = new URL(`${state.host}/accurate${path}`);
  for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== "") url.searchParams.set(key, String(value));
  return parseResponse(await fetch(url, {
    headers: { Authorization: `Bearer ${state.accessToken}`, "X-Session-ID": state.sessionId!, Accept: "application/json" },
    cache: "no-store"
  }));
}

function unwrapList(body: any): any[] {
  const candidates = [body?.d, body?.data, body?.data?.d, body?.result, body?.result?.data, body?.s?.data];
  for (const candidate of candidates) if (Array.isArray(candidate)) return candidate;
  return Array.isArray(body) ? body : [];
}

export async function listDatabases() {
  const body = await baseGet("/api/db-list.do");
  return unwrapList(body).map((x: any) => ({ id: Number(x.id), alias: String(x.alias || `Database ${x.id}`) })).filter((x: any) => x.id);
}

export async function openDatabase(id: number) {
  await authenticatedState(false);
  const body = await baseGet("/api/open-db.do", { id });
  const dbs = await listDatabases();
  const state = await authenticatedState(false);
  const database = dbs.find((d) => d.id === id) || { id, alias: `Database ${id}` };
  const next: OAuthState = { ...state, database, host: body.host, sessionId: body.session };
  if (!next.host || !next.sessionId) throw new Error("Response open-db tidak berisi host/session.");
  await setOAuthState(next);
  return next;
}

export async function rawSalesInvoices() {
  return accurateGet("/api/sales-invoice/list.do", {
    fields: "id,number,transDate,customerId,customerNo",
    "sp.page": 1,
    "sp.pageSize": 10,
    "sp.sort": "transDate|desc"
  });
}

export async function rawSalesInvoiceDetail(id: number) {
  return accurateGet("/api/sales-invoice/detail.do", { id });
}
