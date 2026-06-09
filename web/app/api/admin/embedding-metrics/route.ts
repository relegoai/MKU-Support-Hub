import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, withQueryParams } from '../../_proxy';

export const dynamic = 'force-dynamic';

export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const uploadId = url.searchParams.get('upload_id');
  const limit = url.searchParams.get('limit') ?? '100';

  const upstreamResponse = await fetch(
    withQueryParams('/admin/embedding-metrics', {
      upload_id: uploadId,
      limit,
    }),
    {
      method: 'GET',
      headers: {
        'X-API-Key': backendApiKey,
      },
    }
  ).catch(() => null);

  if (!upstreamResponse) {
    return NextResponse.json({ detail: 'Unable to reach backend admin service' }, { status: 502 });
  }

  const responsePayload = await upstreamResponse.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, { status: upstreamResponse.status });
}
