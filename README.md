# Hepalys — Liver Tumour Detection System

Local, GPU-accelerated web app that wraps the dual-model SegFormer + UNet++ tumour
segmentation pipeline (from the original graduation thesis) with a polished clinical
dashboard, axial viewer, and tumour-to-vessel distance analysis (TotalSegmentator).

```
F:\Tumor DS\
├── models\               trained weights (segformer.pth, unet.pth)
├── data\                 test CT volumes (volume-41.nii, volume-42.nii)
├── logo.png              Hepalys brand asset (served by backend → frontend)
├── backend\              FastAPI inference service
└── frontend\             Next.js 14 web UI (App Router, TypeScript, Tailwind)
```

## One-time setup

### Backend (Python 3.10+ recommended; tested on 3.12)

```powershell
# From F:\Tumor DS\backend
python -m pip install -r requirements.txt
```

First boot will also download `nvidia/mit-b2` from HuggingFace (~300 MB) and, on
first vessel-distance run, TotalSegmentator's task='total' weights (~1 GB).

### Frontend (Node 20+)

```powershell
# From F:\Tumor DS\frontend
npm install
```

## Run

Open **two** PowerShell windows.

### Window 1 — backend (port 8000)

```powershell
cd "F:\Tumor DS\backend"
$env:PYTHONIOENCODING="utf-8"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

You should see `Models loaded on cuda (fusion_head=False)` then `Application startup
complete`. Visit http://127.0.0.1:8000/api/health to confirm.

### Window 2 — frontend (port 3000)

```powershell
cd "F:\Tumor DS\frontend"
npm run dev
```

Then open **http://localhost:3000** in a browser. Drag a `.nii` / `.nii.gz` onto the
upload zone to run the full pipeline.

## What the pipeline does

Each upload goes through:

1. **Load** — read NIfTI, validate as CT, store voxel spacing.
2. **Liver localisation (Pass A)** — full-slice SegFormer-B2 with 4-flip TTA →
   predicted liver mask (3D opening + largest connected component + per-slice hole
   fill). Replaces the GT-based crop used in the research code.
3. **SegFormer tumour (Pass B)** — cropped to the predicted-liver bounding box
   (`margin = 0.10`), 4-flip TTA, class-2 = tumour probability.
4. **UNet++ tumour (Pass B)** — UNet++ / EfficientNet-B4 / SCSE attention, same
   predicted-liver bbox with `expand_box(margin = 0.15)`, 4-flip TTA.
5. **Fusion** — default weighted average `P = 0.6 · P_sf + 0.4 · P_un`; switchable
   at runtime to Smooth-OR or arithmetic average via the dashboard segmented control.
6. **Post-process** — binarise at 0.20, HU sanity gate (-50, 200), 3D fill-holes,
   3D opening, blob filter (size ≥ 500, solidity > 0.10). Final mask is constrained
   to the predicted liver (eroded 2 voxels) — enforces the same "tumour ⊂ liver"
   anatomical constraint that the original GT-driven research code enforced via
   cropping.
7. **Vessel distance (async)** — TotalSegmentator → boolean vessel mask aligned to
   the CT grid → Euclidean distance transform → min/mean tumour-to-vessel distance
   in mm. **Slow** (5–25 min on GPU, first run downloads its weights). The dashboard
   shows segmentation results immediately and fills in the distance when ready.

## Verified numbers (RTX-class GPU, real models, no fakes)

| Volume | Volume (mL) | Mean conf | Slices | Hero z | Dice vs GT | Min vessel | Mean vessel |
|---|---|---|---|---|---|---|---|
| volume-42.nii | 1.49 | 80.4 % | 7 | 105 | **0.818** | 23.4 mm (IVC) | 33.2 mm |
| volume-41.nii | 0.00 (no tumour) | — | 0 | — | 1.000 | n/a | n/a |

Stage timings on volume-42: load 2 s · liver 100 s · segformer 50 s · unet 45 s ·
fusion 0.3 s · postproc 5 s · totalseg ~25 min · distance 11 s.

## Architecture notes

- **One uvicorn worker** so both models are loaded once and the prob caches are
  shared across requests.
- **Two thread executors** — segmentation jobs run on a single-worker ML executor
  (no GPU thrashing); TotalSegmentator runs on a separate executor so vessel
  mapping never blocks an incoming segmentation request.
- **All ML state lives on disk** under `backend/job_store/<id>/` — uploads,
  probability maps, masks, totalsegmentator output, per-slice PNG cache. Job state
  survives a server restart.
- **Refusion** reads cached `prob_sf.npy` + `prob_un.npy` and re-runs only
  fusion + post-process — switching fusion method in the dashboard is sub-second.
- **Slice renders** are server-side composited PNGs at native 512 × 512 with a
  client-side prefetch of ±2 neighbours for smooth scrubbing.

## Frontend routes

| URL | Purpose |
|---|---|
| `/` | Landing + drag-and-drop upload |
| `/process/<job_id>` | Animated stepper while the job runs |
| `/results/<job_id>` | Results dashboard (metrics + hero slice + fusion control) |
| `/viewer/<job_id>` | Deep axial viewer (slider + wheel + keyboard, overlay toggles, W/L) |

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | Process + device |
| GET | `/api/logo` | Brand asset (falls back across known locations) |
| POST | `/api/segment` | Multipart upload — returns `job_id` |
| GET | `/api/jobs` | List all jobs |
| GET | `/api/jobs/{id}/status` | Per-stage status + progress |
| GET | `/api/jobs/{id}/result` | All metrics including vessel distance |
| GET | `/api/jobs/{id}/slice/{z}?overlays=…&wl=&ww=` | Rendered PNG |
| POST | `/api/jobs/{id}/refuse?method=weighted\|smoothor\|average&alpha=…` | Cheap re-fusion |
| GET | `/api/jobs/{id}/mask?which=tumour\|liver\|vessel` | Mask as `.nii.gz` |
| GET | `/api/jobs/{id}/report` | One-page PDF report |

Interactive Swagger UI at http://127.0.0.1:8000/docs.

## Disclaimer

Research / AI-assisted segmentation support — **not a diagnosis**. Final
interpretation remains the responsibility of the radiologist.
