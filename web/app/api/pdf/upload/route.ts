import { NextRequest, NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

const backendUrl = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8000';
const backendApiKey = process.env.BACKEND_API_KEY ?? '';

export async function POST(request: NextRequest) {
  const url = new URL(request.url);
  const sessionId = url.searchParams.get('session_id');
  const studentId = url.searchParams.get('student_id');

  if (!sessionId) {
    return NextResponse.json(
      { detail: 'session_id is required' },
      { status: 400 }
    );
  }

  try {
    const formData = await request.formData();
    const file = formData.get('file');

    if (!file || !(file instanceof File)) {
      return NextResponse.json(
        { detail: 'file is required' },
        { status: 400 }
      );
    }

    // Create FormData for backend
    const backendFormData = new FormData();
    backendFormData.append('file', file);

    const uploadUrl = new URL('/pdf/upload', backendUrl);
    uploadUrl.searchParams.set('session_id', sessionId);
    if (studentId) {
      uploadUrl.searchParams.set('student_id', studentId);
    }

    const upstreamResponse = await fetch(uploadUrl.toString(), {
      method: 'POST',
      headers: {
        'X-API-Key': backendApiKey,
      },
      body: backendFormData,
    }).catch(() => null);

    if (!upstreamResponse) {
      return NextResponse.json(
        { detail: 'Unable to reach backend PDF service' },
        { status: 502 }
      );
    }

    const responsePayload = await upstreamResponse.json().catch(() => ({
      detail: 'Invalid backend response',
    }));

    return NextResponse.json(responsePayload, {
      status: upstreamResponse.status,
    });
  } catch (error) {
    console.error('[PDF Upload Error]', error);
    return NextResponse.json(
      { detail: 'Internal server error' },
      { status: 500 }
    );
  }
}
