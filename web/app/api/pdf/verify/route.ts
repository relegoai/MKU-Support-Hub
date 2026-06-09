import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, withQueryParams } from '../../_proxy';

export const dynamic = 'force-dynamic';

export async function POST(request: NextRequest) {
  const payload = await request.json().catch(() => null);

  if (!payload || typeof payload !== 'object' || typeof payload.upload_id !== 'number' || typeof payload.session_id !== 'string') {
    return NextResponse.json({ detail: 'upload_id and session_id are required' }, { status: 400 });
  }

  const upstreamResponse = await fetch(
    withQueryParams('/pdf/verify', {
      upload_id: payload.upload_id,
      session_id: payload.session_id,
    }),
    {
      method: 'POST',
      headers: {
        'X-API-Key': backendApiKey,
      },
    }
  ).catch(() => null);

  if (!upstreamResponse) {
    return NextResponse.json({ detail: 'Unable to reach backend PDF service' }, { status: 502 });
  }

  const responsePayload = await upstreamResponse.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, { status: upstreamResponse.status });
}
