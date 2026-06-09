'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, FileCheck2, ListFilter, Loader2, RefreshCw, RotateCcw, Shield, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';

type UploadRecord = {
  id: number;
  original_filename: string;
  status: string;
  created_at: string;
};

type MetricRecord = {
  id: number;
  upload_id: number | null;
  batch_size: number | null;
  model: string | null;
  status: string | null;
  error_message: string | null;
  created_at: string;
};

type AuditRecord = {
  id: number;
  admin_user_id: string | null;
  action: string;
  upload_id: number | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

type AlertRecord = {
  id: number;
  event_type: string;
  severity: string;
  message: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

type DashboardState = {
  uploads: UploadRecord[];
  metrics: MetricRecord[];
  auditLogs: AuditRecord[];
  alerts: AlertRecord[];
  metricsSummary: {
    total_batches: number;
    sum_batch_size: number;
    avg_batch_size: number;
  } | null;
};

const initialState: DashboardState = {
  uploads: [],
  metrics: [],
  auditLogs: [],
  alerts: [],
  metricsSummary: null,
};

async function readJson<T>(response: Response): Promise<T> {
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message = payload && typeof payload === 'object' && 'detail' in payload ? String((payload as { detail?: unknown }).detail) : 'Request failed';
    throw new Error(message);
  }
  return payload as T;
}

export function AdminDashboard() {
  const [state, setState] = useState<DashboardState>(initialState);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rejectionReason, setRejectionReason] = useState('');
  const [verifyUploadId, setVerifyUploadId] = useState('');
  const [verifySessionId, setVerifySessionId] = useState('');
  const [verificationResult, setVerificationResult] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [statusFilter, setStatusFilter] = useState('');
  const [filenameSearch, setFilenameSearch] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [autoIngest, setAutoIngest] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [jobStatuses, setJobStatuses] = useState<Record<number, any>>({});
  const jobPollers = useRef<Record<number, boolean>>({});
  const [toasts, setToasts] = useState<Array<{ id: number; message: string }>>([]);

  function addToast(message: string) {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((t) => [...t, { id, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5000);
  }
  const [expandedUploadId, setExpandedUploadId] = useState<number | null>(null);
  const [uploadDetails, setUploadDetails] = useState<Record<number, { metrics: MetricRecord[]; audits: AuditRecord[] }>>({});

  const summary = useMemo(
    () => ({
      uploads: state.uploads.length,
      completed: state.uploads.filter((upload) => upload.status === 'completed').length,
      failed: state.uploads.filter((upload) => upload.status === 'failed').length,
      rolledBack: state.uploads.filter((upload) => upload.status === 'rolled_back').length,
      metrics: state.metrics.length,
    }),
    [state]
  );

  async function loadDashboard() {
    setLoading(true);
    setError(null);
    try {
      const query = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (statusFilter.trim()) {
        query.set('status', statusFilter.trim());
      }
      if (filenameSearch.trim()) {
        query.set('filename_search', filenameSearch.trim());
      }

      const [uploadsResponse, metricsResponse, auditResponse, summaryResponse, alertsResponse] = await Promise.all([
        fetch(`/api/admin/uploads?${query.toString()}`, { cache: 'no-store' }),
        fetch('/api/admin/embedding-metrics', { cache: 'no-store' }),
        fetch('/api/admin/audit-logs', { cache: 'no-store' }),
        fetch('/api/admin/metrics-summary', { cache: 'no-store' }),
        fetch('/api/admin/alerts', { cache: 'no-store' }),
      ]);

      const uploadsPayload = await readJson<{ uploads: UploadRecord[] }>(uploadsResponse);
      const metricsPayload = await readJson<{ metrics: MetricRecord[] }>(metricsResponse);
      const auditPayload = await readJson<{ audit_logs: AuditRecord[] }>(auditResponse);
      const summaryPayload = await readJson<{ total_batches: number; sum_batch_size: number; avg_batch_size: number }>(summaryResponse);
      const alertsPayload = await readJson<{ alerts: AlertRecord[] }>(alertsResponse);

      setState({
        uploads: uploadsPayload.uploads ?? [],
        metrics: metricsPayload.metrics ?? [],
        auditLogs: auditPayload.audit_logs ?? [],
        alerts: alertsPayload.alerts ?? [],
        metricsSummary: summaryPayload,
      });
    } catch (fetchError) {
      setError(fetchError instanceof Error ? fetchError.message : 'Unable to load admin data');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, [page, pageSize, statusFilter, filenameSearch]);

  async function runUploadAction(action: 'approve' | 'reject' | 'rollback', uploadId: number) {
    setSaving(true);
    setError(null);
    // confirmation for destructive actions
    if (action === 'rollback') {
      const ok = confirm('Rollback will remove ingested knowledge for this upload. Continue?');
      if (!ok) {
        setSaving(false);
        return;
      }
    }
    if (action === 'reject') {
      const ok = confirm('Reject upload and mark as failed?');
      if (!ok) {
        setSaving(false);
        return;
      }
    }
    try {
      const response = await fetch(`/api/admin/uploads/${uploadId}/${action}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reason: action === 'reject' ? rejectionReason.trim() || null : null,
        }),
      });
      await readJson(response);
      await loadDashboard();
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : 'Action failed');
    } finally {
      setSaving(false);
    }
  }

  async function fetchUploadDetails(uploadId: number) {
    try {
      const [metricsResp, auditsResp] = await Promise.all([
        fetch(`/api/admin/embedding-metrics?upload_id=${encodeURIComponent(String(uploadId))}`),
        fetch(`/api/admin/audit-logs?upload_id=${encodeURIComponent(String(uploadId))}`),
      ]);
      const metricsPayload = await readJson<{ metrics: MetricRecord[] }>(metricsResp);
      const auditsPayload = await readJson<{ audit_logs: AuditRecord[] }>(auditsResp);
      setUploadDetails((d) => ({ ...d, [uploadId]: { metrics: metricsPayload.metrics ?? [], audits: auditsPayload.audit_logs ?? [] } }));
      setExpandedUploadId(uploadId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load details');
    }
  }

  function findJobForUpload(uploadId: number) {
    const jobs = Object.values(jobStatuses);
    return jobs.find((j: any) => Number(j?.upload_id) === Number(uploadId));
  }

  async function handleFileSelect(event: React.ChangeEvent<HTMLInputElement>) {
    const f = event.target.files && event.target.files[0];
    setSelectedFile(f ?? null);
  }

  async function submitUpload() {
    if (!selectedFile) {
      setError('Select a PDF to upload.');
      return;
    }

    // client-side validation
    if (selectedFile.type !== 'application/pdf' && !selectedFile.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files are supported.');
      return;
    }
    const maxSizeMb = Number(process.env.NEXT_PUBLIC_MAX_PDF_SIZE_MB ?? '20');
    if (selectedFile.size > maxSizeMb * 1024 * 1024) {
      setError(`PDF too large. Max ${maxSizeMb} MB`);
      return;
    }

    setUploading(true);
    setError(null);
    setUploadProgress(0);

    // optimistic UI: insert a temporary upload row
    const tempId = -Date.now();
    const tempItem: UploadRecord = { id: tempId, original_filename: selectedFile.name, status: 'processing', created_at: new Date().toISOString() };
    setState((s) => ({ ...s, uploads: [tempItem, ...s.uploads] }));

    try {
      const fd = new FormData();
      fd.append('file', selectedFile, selectedFile.name);
      fd.append('auto_ingest', String(autoIngest));

      const resp = await fetch('/api/admin/uploads/file', {
        method: 'POST',
        body: fd,
      });

      const payload = await readJson<any>(resp);
      // if a job was started for ingestion, poll its status
      const jobId = payload?.ingest?.job_id;
      const createdUploadId = payload?.upload_id;
      if (jobId) {
        void pollJob(Number(jobId), Number(createdUploadId));
      }
      setSelectedFile(null);
      setAutoIngest(false);
      // refresh list to replace temp item
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
      // remove temp item on failure
      setState((s) => ({ ...s, uploads: s.uploads.filter((u) => u.id !== tempId) }));
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  }

  async function pollJob(jobId: number, uploadId?: number) {
    if (!jobId) return;
    if (jobPollers.current[jobId]) return;
    jobPollers.current[jobId] = true;
    try {
      while (true) {
        const resp = await fetch(`/api/admin/ingest/${encodeURIComponent(String(jobId))}`, { cache: 'no-store' });
        if (!resp.ok) {
          setError('Failed to fetch job status');
          break;
        }
        const job = await resp.json().catch(() => null);
        if (!job) break;
        setJobStatuses((s) => ({ ...s, [jobId]: job }));
        // notify on completion or failure
        if (job.status === 'completed' || job.status === 'failed') {
          const inserted = job.result?.inserted ?? job.result?.inserted_count ?? 0;
          addToast(`Ingestion for upload #${uploadId ?? job.upload_id} ${job.status} — inserted ${inserted}`);
        }
        // reflect temporary upload status
        if (uploadId) {
          setState((s) => ({
            ...s,
            uploads: s.uploads.map((u) => (u.id === uploadId ? { ...u, status: job.status === 'running' ? 'refreshing' : u.status } : u)),
          }));
        }

        if (job.status === 'completed' || job.status === 'failed') {
          // refresh list and stop polling
          await loadDashboard();
          break;
        }
        // wait before polling again
        // eslint-disable-next-line no-await-in-loop
        await new Promise((r) => setTimeout(r, 3000));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Job poll error');
    } finally {
      jobPollers.current[jobId] = false;
    }
  }

  async function runVerification() {
    if (!verifyUploadId.trim() || !verifySessionId.trim()) {
      setError('Upload ID and session ID are required for verification.');
      return;
    }

    setSaving(true);
    setError(null);
    setVerificationResult(null);
    try {
      const response = await fetch('/api/pdf/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          upload_id: Number(verifyUploadId),
          session_id: verifySessionId.trim(),
        }),
      });
      const payload = await readJson<{ passed?: boolean; checks?: Array<{ ok?: boolean }>; error?: string }>(response);
      setVerificationResult(payload.error ? payload.error : payload.passed ? 'Verification passed.' : 'Verification returned warnings.');
      await loadDashboard();
    } catch (verificationError) {
      setVerificationResult(null);
      setError(verificationError instanceof Error ? verificationError.message : 'Verification failed');
    } finally {
      setSaving(false);
    }
  }

  const metricsSummary = state.metricsSummary ?? { total_batches: 0, sum_batch_size: 0, avg_batch_size: 0 };

  return (
    <main className="min-h-screen bg-[radial-gradient(circle_at_top,_rgba(36,91,130,0.12),_transparent_35%),linear-gradient(180deg,_#f8fafc_0%,_#eef4f8_100%)] px-4 py-6 text-gray-900 sm:px-6 lg:px-8">
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-6">
        <section className="overflow-hidden rounded-[2rem] border border-white/60 bg-white/85 shadow-[0_20px_60px_rgba(15,23,42,0.08)] backdrop-blur">
          <div className="flex flex-col gap-6 p-6 sm:p-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-3xl space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-[0.22em] text-mku-blue">
                <Shield className="h-3.5 w-3.5" />
                Admin Console
              </div>
              <h1 className="text-3xl font-black tracking-tight text-gray-950 sm:text-4xl lg:text-5xl">
                Knowledge Base Uploads, verification, and audit history.
              </h1>
              <p className="max-w-2xl text-sm leading-7 text-gray-600 sm:text-base">
                Review uploads, filter and page through the intake queue, trigger verification, approve, reject, or roll back content, and inspect the processing trail without leaving the web app.
              </p>
            </div>

            <div className="flex flex-wrap gap-3">
              <Button variant="secondary" onClick={() => void loadDashboard()} className="border border-gray-200 bg-white">
                <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
            </div>
          </div>
        </section>

        <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {[
            { label: 'Uploads', value: summary.uploads, icon: ListFilter },
            { label: 'Completed', value: summary.completed, icon: CheckCircle2 },
            { label: 'Failed', value: summary.failed, icon: AlertTriangle },
            { label: 'Rolled back', value: summary.rolledBack, icon: RotateCcw },
          ].map((item) => (
            <Card key={item.label} className="border border-gray-200/80 bg-white/90 shadow-sm">
              <CardContent className="flex items-center justify-between gap-4 p-5">
                <div>
                  <div className="text-sm font-medium text-gray-500">{item.label}</div>
                  <div className="mt-2 text-3xl font-black text-gray-950">{item.value}</div>
                </div>
                <div className="rounded-2xl border border-blue-100 bg-blue-50 p-3 text-mku-blue">
                  <item.icon className="h-5 w-5" />
                </div>
              </CardContent>
            </Card>
          ))}
        </section>

        {error ? (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        ) : null}

        <section className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
          <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
            <CardHeader className="border-b border-gray-100">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div>
                  <CardTitle>Upload PDF</CardTitle>
                  <CardDescription>Admin upload: add knowledge-base PDFs and refresh the active global KB.</CardDescription>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-sm text-gray-500">Max size: {process.env.NEXT_PUBLIC_MAX_PDF_SIZE_MB ?? '20'} MB</div>
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-6">
              <div className="flex flex-col gap-4">
                <input type="file" accept="application/pdf" onChange={handleFileSelect} />
                <div className="flex items-center gap-2">
                  <input id="auto-ingest-top" type="checkbox" checked={autoIngest} onChange={(e) => setAutoIngest(e.target.checked)} />
                  <label htmlFor="auto-ingest-top" className="text-sm text-gray-600">Refresh KB after upload</label>
                </div>
                <div className="flex gap-3">
                  <Button onClick={() => void submitUpload()} disabled={uploading || !selectedFile}>
                    {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                    Upload PDF
                  </Button>
                  <div className="text-sm text-gray-500 self-center">{selectedFile ? selectedFile.name : 'No file selected.'}</div>
                </div>
                {uploadProgress !== null ? (
                  <div className="w-full bg-gray-100 rounded-full h-2">
                    <div className="bg-mku-blue h-2 rounded-full" style={{ width: `${uploadProgress}%` }} />
                  </div>
                ) : null}
              </div>
            </CardContent>
          </Card>
          <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
            <CardHeader className="border-b border-gray-100">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div>
                  <CardTitle>Recent uploads</CardTitle>
                  <CardDescription>Approve, reject, or roll back the latest knowledge-base uploads.</CardDescription>
                </div>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <Input value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} placeholder="Status filter" />
                  <Input value={filenameSearch} onChange={(event) => setFilenameSearch(event.target.value)} placeholder="Filename search" />
                  <Input value={String(page)} onChange={(event) => setPage(Math.max(1, Number(event.target.value) || 1))} placeholder="Page" inputMode="numeric" />
                  <Input value={String(pageSize)} onChange={(event) => setPageSize(Math.max(1, Number(event.target.value) || 10))} placeholder="Page size" inputMode="numeric" />
                </div>
              </div>
            </CardHeader>
            <CardContent className="overflow-x-auto p-0">
              <div className="min-w-[860px]">
                <div className="grid grid-cols-[90px_1.2fr_120px_160px_210px] gap-3 border-b border-gray-100 px-6 py-3 text-xs font-semibold uppercase tracking-[0.18em] text-gray-500">
                  <div>ID</div>
                  <div>Filename</div>
                  <div>Status</div>
                  <div>Created</div>
                  <div>Actions</div>
                </div>
                {loading ? (
                  <div className="px-6 py-10 text-sm text-gray-500">Loading uploads...</div>
                ) : null}
                {state.uploads.map((upload) => {
                  const details = uploadDetails[upload.id];
                  return (
                    <div key={upload.id} className="border-b border-gray-100 last:border-b-0">
                      <div className="grid grid-cols-[90px_1.2fr_120px_160px_210px] gap-3 px-6 py-4 text-sm">
                        <div className="font-semibold text-gray-700">#{upload.id}</div>
                        <div className="truncate text-gray-900">{upload.original_filename}</div>
                        <div className="flex items-center gap-2">
                          <div className="capitalize text-gray-600">{upload.status}</div>
                          {(() => {
                            const job = findJobForUpload(upload.id);
                            if (!job) return null;
                            const status = job.status ?? 'pending';
                            const badgeClass = status === 'running' || status === 'pending' ? 'bg-yellow-100 text-yellow-800' : status === 'completed' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700';
                            const inserted = job.result?.inserted ?? job.result?.inserted_count ?? null;
                            return (
                              <div className={`rounded-full px-2 py-0.5 text-xs font-semibold ${badgeClass}`}>
                                {status}{inserted ? ` • ${inserted}` : ''}
                              </div>
                            );
                          })()}
                        </div>
                        <div className="text-gray-500">{new Date(upload.created_at).toLocaleString()}</div>
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" onClick={() => void runUploadAction('approve', upload.id)} disabled={saving || upload.status === 'rolled_back'}>
                            <CheckCircle2 className="h-4 w-4" />
                            Approve
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => { setVerifyUploadId(String(upload.id)); window.scrollTo({ top: 0, behavior: 'smooth' }); }}>
                            <FileCheck2 className="h-4 w-4" />
                            Verify
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void runUploadAction('reject', upload.id)}
                            disabled={saving}
                            className="border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100"
                          >
                            <AlertTriangle className="h-4 w-4" />
                            Reject
                          </Button>
                          <Button size="sm" variant="secondary" onClick={() => { if (expandedUploadId === upload.id) { setExpandedUploadId(null); } else { void fetchUploadDetails(upload.id); } }}>
                            <ListFilter className="h-4 w-4" />
                            Details
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void runUploadAction('rollback', upload.id)}
                            disabled={saving || upload.status !== 'completed'}
                            className="border border-gray-200 bg-white text-gray-800 hover:bg-gray-50"
                          >
                            <RotateCcw className="h-4 w-4" />
                            Rollback
                          </Button>
                        </div>
                      </div>

                      {expandedUploadId === upload.id ? (
                        <div className="px-6 pb-4">
                          <div className="grid gap-3 sm:grid-cols-2">
                            <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                              <div className="font-semibold">Embedding metrics</div>
                              <div className="mt-2 text-sm text-gray-600">Batches: {details?.metrics?.length ?? 0}</div>
                            </div>
                            <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                              <div className="font-semibold">Audit events</div>
                              <div className="mt-2 text-sm text-gray-600">{details?.audits?.length ?? 0} events</div>
                            </div>
                          </div>
                          {/* Job details */}
                          {(() => {
                            const job = findJobForUpload(upload.id);
                            if (!job) return null;
                            return (
                              <div className="mt-4 rounded-2xl border border-gray-100 bg-white px-4 py-3 text-sm">
                                <div className="font-semibold">KB refresh job #{job.id} — {job.status}</div>
                                <div className="mt-2 text-xs text-gray-500">created: {job.created_at} • updated: {job.updated_at}</div>
                                {job.error_message ? <div className="mt-2 text-rose-700">Error: {job.error_message}</div> : null}
                                <div className="mt-2">
                                  <pre className="max-h-40 overflow-auto text-xs">{JSON.stringify(job.result ?? {}, null, 2)}</pre>
                                </div>
                              </div>
                            );
                          })()}
                        </div>
                      ) : null}
                    </div>
                  );
                })}
                {!state.uploads.length ? (
                  <div className="px-6 py-10 text-sm text-gray-500">No uploads match the current filters.</div>
                ) : null}
              </div>
            </CardContent>
          </Card>

          <div className="flex flex-col gap-6">
            <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
              <CardHeader className="border-b border-gray-100">
                <CardTitle>Verification</CardTitle>
                <CardDescription>Run a retrieval-quality check for a given upload/session pair.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 pt-6">
                <Input value={verifyUploadId} onChange={(event) => setVerifyUploadId(event.target.value)} placeholder="Upload ID" inputMode="numeric" />
                <Input value={verifySessionId} onChange={(event) => setVerifySessionId(event.target.value)} placeholder="Session ID" />
                <Button onClick={() => void runVerification()} disabled={saving} className="w-full">
                  {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileCheck2 className="h-4 w-4" />}
                  Verify upload
                </Button>
                {verificationResult ? (
                  <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
                    {verificationResult}
                  </div>
                ) : null}
              </CardContent>
            </Card>

            
            <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
              <CardHeader className="border-b border-gray-100">
                <CardTitle>Admin context</CardTitle>
                <CardDescription>Shared inputs for approval and rejection actions.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 pt-6">
                <Input value={rejectionReason} onChange={(event) => setRejectionReason(event.target.value)} placeholder="Rejection reason (optional)" />
                <p className="text-xs leading-6 text-gray-500">Admin access is validated via the server-side API key mapping (no manual ID required).</p>
              </CardContent>
            </Card>
          </div>
        </section>

        <section className="grid gap-6 xl:grid-cols-3">
          <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
            <CardHeader className="border-b border-gray-100">
              <CardTitle>Embedding metrics</CardTitle>
              <CardDescription>Recent embedding batch calls and failures.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-6">
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="text-xs uppercase tracking-[0.18em] text-gray-500">Batches</div>
                  <div className="mt-2 text-2xl font-black text-gray-950">{metricsSummary.total_batches}</div>
                </div>
                <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="text-xs uppercase tracking-[0.18em] text-gray-500">Total size</div>
                  <div className="mt-2 text-2xl font-black text-gray-950">{metricsSummary.sum_batch_size}</div>
                </div>
                <div className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="text-xs uppercase tracking-[0.18em] text-gray-500">Avg size</div>
                  <div className="mt-2 text-2xl font-black text-gray-950">{metricsSummary.avg_batch_size.toFixed(1)}</div>
                </div>
              </div>
              {state.metrics.slice(0, 8).map((metric) => (
                <div key={metric.id} className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="flex items-center justify-between gap-3">
                    <div className="font-semibold text-gray-800">Upload {metric.upload_id ?? 'n/a'}</div>
                    <div className={`rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] ${metric.status === 'failed' ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'}`}>
                      {metric.status ?? 'unknown'}
                    </div>
                  </div>
                  <div className="mt-2 text-gray-600">
                    Model: {metric.model ?? 'n/a'} • Batch size: {metric.batch_size ?? 'n/a'}
                  </div>
                  {metric.error_message ? <div className="mt-2 text-rose-700">{metric.error_message}</div> : null}
                </div>
              ))}
              {!state.metrics.length ? <div className="text-sm text-gray-500">No metric rows yet.</div> : null}
            </CardContent>
          </Card>

          <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
            <CardHeader className="border-b border-gray-100">
              <CardTitle>Audit trail</CardTitle>
              <CardDescription>Recent admin actions and metadata.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-6">
              {state.auditLogs.slice(0, 8).map((entry) => (
                <div key={entry.id} className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="flex items-center justify-between gap-3">
                    <div className="font-semibold text-gray-800">{entry.action}</div>
                    <div className="text-xs text-gray-500">{new Date(entry.created_at).toLocaleString()}</div>
                  </div>
                  <div className="mt-2 text-gray-600">
                    Admin: {entry.admin_user_id ?? 'n/a'} • Upload: {entry.upload_id ?? 'n/a'}
                  </div>
                </div>
              ))}
              {!state.auditLogs.length ? <div className="text-sm text-gray-500">No audit events yet.</div> : null}
            </CardContent>
          </Card>

          <Card className="border border-gray-200/80 bg-white/90 shadow-sm">
            <CardHeader className="border-b border-gray-100">
              <CardTitle>Alerts</CardTitle>
              <CardDescription>Embedding fallback and operational signals.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 pt-6">
              {state.alerts.slice(0, 8).map((alert) => (
                <div key={alert.id} className="rounded-2xl border border-gray-100 bg-gray-50 px-4 py-3 text-sm">
                  <div className="flex items-center justify-between gap-3">
                    <div className="font-semibold text-gray-800">{alert.event_type}</div>
                    <div className="text-xs text-gray-500">{new Date(alert.created_at).toLocaleString()}</div>
                  </div>
                  <div className="mt-2 text-gray-600">Severity: {alert.severity}</div>
                  <div className="mt-2 text-gray-600">{alert.message}</div>
                </div>
              ))}
              {!state.alerts.length ? <div className="text-sm text-gray-500">No alerts recorded yet.</div> : null}
            </CardContent>
          </Card>
        </section>
      </div>
      {/* Toasts */}
      <div className="fixed bottom-4 right-4 flex flex-col gap-2 z-50">
        {toasts.map((t) => (
          <div key={t.id} className="rounded-xl border border-gray-200 bg-white px-4 py-2 text-sm shadow">
            {t.message}
          </div>
        ))}
      </div>
    </main>
  );
}
