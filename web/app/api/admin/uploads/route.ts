import { NextRequest, NextResponse } from 'next/server';
import { backendApiKey, withQueryParams } from '../../_proxy';

export const dynamic = 'force-dynamic';

export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const page = url.searchParams.get('page') ?? '1';
  const pageSize = url.searchParams.get('page_size') ?? '50';
  const status = url.searchParams.get('status');
  const filenameSearch = url.searchParams.get('filename_search');

  const upstreamResponseWithFilters = await fetch(
    withQueryParams('/admin/uploads', {
      page,
      page_size: pageSize,
      status,
      filename_search: filenameSearch,
    }),
    {
      method: 'GET',
      headers: {
        'X-API-Key': backendApiKey,
      },
    }
  ).catch(() => null);

  if (!upstreamResponseWithFilters) {
    return NextResponse.json({ detail: 'Unable to reach backend admin service' }, { status: 502 });
  }

  const responsePayload = await upstreamResponseWithFilters.json().catch(() => ({ detail: 'Invalid backend response' }));

  return NextResponse.json(responsePayload, {
    status: upstreamResponseWithFilters.status,
  });
}
