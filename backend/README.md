# Hepalys backend

FastAPI inference service for the Hepalys liver-tumour pipeline.

See `../README.md` for the full project README. Quick reference for backend-only work:

```powershell
python -m pip install -r requirements.txt
$env:PYTHONIOENCODING="utf-8"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Layout

```
app/
  config.py              env vars + device detection
  main.py                FastAPI app, lifespan, executors
  jobs.py                JobStore (on-disk per-job state)
  worker.py              run_segmentation / run_vessel_distance / refuse
  schemas.py             pydantic API contracts
  api/
    meta.py              /api/health, /api/logo
    segment.py           POST /api/segment
    jobs.py              status / result / slice / refuse / mask / report
  pipeline/
    io_nifti.py          load + validate CT NIfTI
    preprocess.py        HU window, z-resample, 2.5D triplet, bbox helpers
    models.py            SegFormer + UNet++ load
    liver_pass.py        Pass A: predicted liver mask
    tumour_pass.py       Pass B: cropped SegFormer + UNet++
    fusion.py            weighted / smooth-OR / average / learned
    postprocess.py       binarise + HU gate + liver constraint + blob filter
    metrics.py           volume / confidence / Dice
    distance.py          TotalSegmentator + EDT + cKDTree
    render.py            PNG renderer (PIL)
    report.py            ReportLab PDF
scripts/
  run_pipeline_test.py   E2E test on a data/ volume (no FastAPI)
  diagnose_volume.py     Compare pipeline output to a GT segmentation
job_store/               per-job artefacts (created at runtime)
```

## Useful one-liners

```powershell
# E2E test without TotalSegmentator (fast)
python -m scripts.run_pipeline_test volume-42 --no-vessel

# Full pipeline (slow first run)
python -m scripts.run_pipeline_test volume-42

# Diagnose a finished job against GT
python -m scripts.diagnose_volume <job_id> "F:\Tumor DS\data\segmentation-42.nii"
```

## Environment variables

See `.env.example`. The defaults match the layout described in the project README.
