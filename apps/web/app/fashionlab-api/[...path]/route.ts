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
  const config = apiOrigin();
  const target = new URL(`${config.origin}/${path.map(encodeURIComponent).join("/")}`);
  target.search = request.nextUrl.search;
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.delete("content-length");
  headers.delete("authorization");
  if (config.token) headers.set("Authorization", `Bearer ${config.token}`);
  const body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
  const upstream = await fetch(target, {
    method: request.method,
    headers,
    body,
    redirect: "manual",
    cache: "no-store",
  });
  const responseHeaders = new Headers(upstream.headers);
  responseHeaders.delete("content-encoding");
  responseHeaders.delete("transfer-encoding");
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export const dynamic = "force-dynamic";
export async function GET(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function POST(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function PATCH(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function PUT(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
export async function DELETE(request: NextRequest, context: { params: Promise<{ path: string[] }> }) { return proxy(request, context); }
