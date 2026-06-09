import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, withQueryParams } from '../../../../_proxy';

export const dynamic = 'force-dynamic';

export async function POST(request: NextRequest, context: { params: Promise<{ uploadId: string }> }) {
  const { uploadId } = await context.params;
  const payload = await request.json().catch(() => ({}));

  const upstreamResponse = await fetch(
    withQueryParams(`/admin/uploads/${encodeURIComponent(uploadId)}/reject`, {
      admin_user_id: typeof payload.admin_user_id === 'string' ? payload.admin_user_id : null,
      reason: typeof payload.reason === 'string' ? payload.reason : null,
    }),
    {
      method: 'POST',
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
