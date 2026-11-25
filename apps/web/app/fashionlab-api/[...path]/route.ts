import type { NextRequest } from "next/server";

function apiOrigin(): { origin: string; token: string | null; remote: boolean } {
  const value = process.env.FASHIONLAB_API_URL ?? "http://127.0.0.1:8000";
  const url = new URL(value);
  if (!["http:", "https:"].includes(url.protocol)) throw new Error("FASHIONLAB_API_URL must be HTTP(S)");
  const host = url.hostname.toLowerCase();
  const loopback = host === "localhost" || host === "::1" || /^127(?:\.\d{1,3}){3}$/.test(host);
  const token = process.env.FASHIONLAB_REMOTE_API_TOKEN?.trim() || null;
  if (!loopback && !token) {
    throw new Error("Remote FASHIONLAB_API_URL requires FASHIONLAB_REMOTE_API_TOKEN in the Next.js server environment");
  }
  return { origin: url.toString().replace(/\/$/, ""), token, remote: !loopback };
}

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await context.params;
  try {
  const config = apiOrigin();
  const requestOrigin = request.headers.get("origin");
  const incomingHost = request.headers.get("host") ?? "";
  const incomingHostname = new URL(`http://${incomingHost}`).hostname;
  const trustedHosts = new Set(["localhost", "127.0.0.1", "[::1]", ...(process.env.FASHIONLAB_ALLOWED_HOSTS ?? "").split(",")]);
  if (!trustedHosts.has(incomingHostname)) return Response.json({detail:"Untrusted Host header"}, {status:400});
  if (requestOrigin && requestOrigin !== `${request.nextUrl.protocol}//${incomingHost}`) return Response.json({detail:"Untrusted request origin"}, {status:403});
  const target = new URL(`${config.origin}/${path.map(encodeURIComponent).join("/")}`);
  target.search = request.nextUrl.search;
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.delete("content-length");
  headers.delete("authorization");
  if (config.token) headers.set("Authorization", `Bearer ${config.token}`);
  const maxBytes = 256 * 1024 * 1024;
  let body: Uint8Array | undefined;
  if (request.method !== "GET" && request.method !== "HEAD" && request.body) {
    const reader = request.body.getReader();
    const chunks: Uint8Array[] = []; let count = 0;
    while (true) {
      const part = await reader.read(); if (part.done) break;
      count += part.value.byteLength;
      if (count > maxBytes) { await reader.cancel(); return Response.json({detail:"Request exceeds 256 MiB"}, {status:413}); }
      chunks.push(part.value);
    }
    body = new Uint8Array(count); let offset = 0;
    for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.byteLength; }
  }
  const upstream = await fetch(target, {
    signal: AbortSignal.timeout(120_000),
    method: request.method,
    headers,
    body: body as BodyInit | undefined,
    redirect: "manual",
    cache: "no-store",
  });
  const responseHeaders = new Headers(upstream.headers);
  responseHeaders.delete("content-encoding");
  responseHeaders.delete("content-length");
  responseHeaders.delete("transfer-encoding");
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    return Response.json({detail:"FashionLab runtime is unavailable. Start the API and check its configured address and token."}, {status:503});
  }
}

export const dynamic = "force-dynamic";
export async function GET(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function POST(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function PATCH(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function PUT(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function DELETE(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
