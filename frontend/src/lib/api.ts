// Typed API client for the Hepalys backend.
// In dev, requests go through Next's rewrite (/api/* → http://localhost:8000/api/*).
// In production, the same path works if the frontend is served behind the same proxy.

export type StageStatus = "pending" | "running" | "done" | "skipped" | "error";

export interface Stage {
  name: string;
  status: StageStatus;
  seconds: number;
  error: string | null;
  started_at: number | null;
}

export interface JobStatus {
  job_id: string;
  filename: string;
  created_at: number;
  status: "queued" | "running" | "segmentation_done" | "done" | "error";
  error: string | null;
  progress_segmentation: number;
  progress_total: number;
  stages: Stage[];
}

export interface JobResult {
  job_id: string;
  filename: string;
  status: string;
  device: string;
  shape: [number, number, number] | null;
  spacing_mm: [number, number, number] | null;
  voxel_volume_mm3: number | null;
  fusion_method: string;
  fusion_alpha: number;
  tumour_voxels: number | null;
  tumour_volume_mm3: number | null;
  tumour_volume_ml: number | null;
  mean_confidence: number | null;
  n_tumour_slices: number | null;
  hero_slice: number | null;
  no_tumour_detected: boolean;
  dice_vs_gt: number | null;
  min_dist_mm: number | null;
  mean_dist_mm: number | null;
  risk_flag: boolean;
  vessel_file_used: string | null;
  nearest_tumour_voxel: number[] | null;
  nearest_vessel_voxel: number[] | null;
  stages: Stage[];
}

export interface SubmitJobOut {
  job_id: string;
  filename: string;
  status: string;
}

export interface RefuseOut {
  job_id: string;
  fusion_method: string;
  tumour_volume_ml: number | null;
  tumour_volume_mm3: number | null;
  mean_confidence: number | null;
  n_tumour_slices: number | null;
  hero_slice: number | null;
  no_tumour_detected: boolean;
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(`GET ${path} -> ${r.status} ${await r.text()}`);
  return r.json();
}

async function post<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { method: "POST", ...init });
  if (!r.ok) throw new Error(`POST ${path} -> ${r.status} ${await r.text()}`);
  return r.json();
}

export const api = {
  async submit(file: File): Promise<SubmitJobOut> {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch("/api/segment", { method: "POST", body: fd });
    if (!r.ok) {
      let detail = "";
      try { detail = (await r.json())?.detail ?? ""; } catch { /* ignore */ }
      throw new Error(detail || `Upload failed (${r.status})`);
    }
    return r.json();
  },
  status: (jobId: string) => get<JobStatus>(`/api/jobs/${jobId}/status`),
  result: (jobId: string) => get<JobResult>(`/api/jobs/${jobId}/result`),
  refuse: (jobId: string, method: string, alpha = 0.6) =>
    post<RefuseOut>(`/api/jobs/${jobId}/refuse?method=${method}&alpha=${alpha}`),
  invalidateCache: (jobId: string) =>
    post<{ ok: boolean }>(`/api/jobs/${jobId}/invalidate-cache`),
  slice: (jobId: string, z: number, overlays: string[], opts?: { wl?: number; ww?: number }) => {
    const params = new URLSearchParams({
      overlays: overlays.join(","),
      wl: String(opts?.wl ?? 50),
      ww: String(opts?.ww ?? 400),
    });
    return `/api/jobs/${jobId}/slice/${z}?${params.toString()}`;
  },
  maskUrl: (jobId: string, which: "tumour" | "liver" | "vessel" = "tumour") =>
    `/api/jobs/${jobId}/mask?which=${which}`,
  reportUrl: (jobId: string) => `/api/jobs/${jobId}/report`,
  logoUrl: () => `/api/logo`,
};
