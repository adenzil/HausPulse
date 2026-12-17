import type { components } from "./schema";

export type Schema = components["schemas"];

export class Failure extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  body?: unknown,
  headers: Record<string, string> = {},
  method = body !== undefined ? "POST" : "GET",
): Promise<T> {
  const requestHeaders: Record<string, string> = { ...headers };
  if (body !== undefined) {
    requestHeaders["Content-Type"] = "application/json";
  }
  const response = await fetch("/api/v1/" + path, {
    method,
    headers: requestHeaders,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) {
    let message = response.statusText || "Request failed";
    try {
      const payload = (await response.json()) as {
        error?: { message?: string };
      };
      if (payload?.error?.message) {
        message = payload.error.message;
      }
    } catch {
      // Non-JSON error response (e.g. proxy 404/413/502).
    }
    throw new Failure(response.status, message);
  }
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>);
}
