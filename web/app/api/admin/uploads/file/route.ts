import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, backendUrl } from '../../../_proxy';

export const dynamic = 'force-dynamic';

export async function POST(request: NextRequest) {
  // Forward multipart/form-data to backend /admin/uploads/file
  const contentType = request.headers.get('content-type') || undefined;

  const upstreamUrl = new URL('/admin/uploads/file', backendUrl).toString();

  const bodyBuffer = await request.arrayBuffer().catch(() => null);

  const upstreamResponse = await fetch(upstreamUrl, {
    method: 'POST',
    headers: {
      'X-API-Key': backendApiKey,
      ...(contentType ? { 'Content-Type': contentType } : {}),
    },
    body: bodyBuffer ? bodyBuffer : undefined,
  }).catch(() => null);

  if (!upstreamResponse) {
    return NextResponse.json({ detail: 'Unable to reach backend admin service' }, { status: 502 });
  }

  const responsePayload = await upstreamResponse.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, { status: upstreamResponse.status });
}
