# Hepalys frontend

Next.js 14 (App Router) + TypeScript + Tailwind UI for the Hepalys pipeline.

```powershell
npm install
npm run dev          # http://localhost:3000
```

The frontend talks to FastAPI through the rewrite in `next.config.mjs` —
all `/api/*` requests are forwarded to `NEXT_PUBLIC_API_URL` (defaults to
`http://localhost:8000`). Override in `.env.local`.

## Pages

- `src/app/page.tsx` — landing + drag-and-drop upload
- `src/app/process/[id]/page.tsx` — animated processing stepper
- `src/app/results/[id]/page.tsx` — dashboard (metrics + hero slice + fusion toggle)
- `src/app/viewer/[id]/page.tsx` — deep axial viewer

## Design system

- Palette: `tailwind.config.ts`. Primary navy `#0D3B4F`, accent teal `#1F6F8B`,
  alert orange `#E8632A` (reserved for the < 20 mm risk badge).
- Typography: Inter via `next/font/google`. Tabular numerals on all metric cards.
- Cards: `rounded-card` (1 rem) + hairline borders + soft shadow.
- Reusable primitives in `src/components/ui/` (`Button`, `Card`, `Badge`, `Toggle`,
  `Stat`, `SegmentedControl`).
- Restrained motion via `framer-motion`: count-up on metrics, single pulse on
  CRITICAL risk badges, stage glyphs animate when they flip to done.
