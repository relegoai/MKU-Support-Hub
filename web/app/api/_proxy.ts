export const backendUrl = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8000';
export const backendApiKey = process.env.BACKEND_API_KEY ?? '';

export function withQueryParams(url: string, params: Record<string, string | number | null | undefined>) {
  const target = new URL(url, backendUrl);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined && String(value).trim() !== '') {
      target.searchParams.set(key, String(value));
    }
  });
  return target.toString();
}
