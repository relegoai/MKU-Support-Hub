import { NextRequest, NextResponse } from 'next/server';

const backendUrl = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8000';
const backendApiKey = process.env.BACKEND_API_KEY ?? '';

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ sessionId: string }> },
) {
  const { sessionId } = await context.params;
  const encodedSessionId = encodeURIComponent(sessionId);

  const upstreamResponse = await fetch(new URL(`/chat/${encodedSessionId}/history`, backendUrl), {
    method: 'GET',
    headers: {
      'X-API-Key': backendApiKey,
    },
  }).catch(() => null);

  if (!upstreamResponse) {
    return NextResponse.json({ detail: 'Unable to reach backend chat service' }, { status: 502 });
  }

  const responsePayload = await upstreamResponse.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, {
    status: upstreamResponse.status,
  });
}
