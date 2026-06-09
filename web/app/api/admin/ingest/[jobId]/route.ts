import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, backendUrl } from '../../../_proxy';

export const dynamic = 'force-dynamic';

export async function GET(request: NextRequest, context: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await context.params;
  const upstream = await fetch(`${backendUrl}/admin/ingest/${encodeURIComponent(jobId)}`, {
    method: 'GET',
    headers: { 'X-API-Key': backendApiKey },
  }).catch(() => null);

  if (!upstream) {
    return NextResponse.json({ detail: 'Unable to reach backend admin service' }, { status: 502 });
  }

  const payload = await upstream.json().catch(() => ({ detail: 'Invalid backend response' }));
  return NextResponse.json(payload, { status: upstream.status });
}
