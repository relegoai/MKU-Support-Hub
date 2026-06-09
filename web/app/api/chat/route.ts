import { NextRequest, NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

const backendUrl = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8000';
const backendApiKey = process.env.BACKEND_API_KEY ?? '';

export async function POST(request: NextRequest) {
  const payload = await request.json().catch(() => null);

  if (!payload || typeof payload !== 'object' || !('message' in payload) || typeof payload.message !== 'string') {
    return NextResponse.json({ detail: 'message is required' }, { status: 400 });
  }

  const isStreamRequest = payload && typeof payload === 'object' && payload.stream === true;

  const upstreamResponse = await fetch(new URL(isStreamRequest ? '/chat/stream' : '/chat/', backendUrl), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': backendApiKey,
    },
    body: JSON.stringify(payload),
  }).catch(() => null);

  if (!upstreamResponse) {
    return NextResponse.json({ detail: 'Unable to reach backend chat service' }, { status: 502 });
  }

  if (isStreamRequest) {
    return new Response(upstreamResponse.body, {
      status: upstreamResponse.status,
      headers: {
        'Content-Type': upstreamResponse.headers.get('content-type') ?? 'text/plain; charset=utf-8',
      },
    });
  }

  const responsePayload = await upstreamResponse.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, {
    status: upstreamResponse.status,
  });
}
