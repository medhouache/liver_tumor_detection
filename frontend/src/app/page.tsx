import { Dropzone } from "@/components/upload/Dropzone";

const FEATURES = [
  {
    title: "Dual-model segmentation",
    body: "SegFormer-B2 and UNet++ with EfficientNet-B4 each produce a tumour probability map. Fused with the thesis-validated weighted average (α = 0.6).",
  },
  {
    title: "Predicted-liver ROI",
    body: "A first SegFormer pass localises the liver, then both models run on the same crop. No ground-truth mask required at inference.",
  },
  {
    title: "Vessel-distance analysis",
    body: "TotalSegmentator maps the abdominal vessels; the Euclidean distance transform measures tumour proximity in mm. Flagged when < 20 mm.",
  },
];

export default function Landing() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-12 md:py-16">
      <div className="text-center mb-12 md:mb-16">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary-50 border border-primary-100 text-[11px] font-semibold text-primary uppercase tracking-wider mb-5">
          <span className="w-1.5 h-1.5 rounded-full bg-primary" /> Local inference · no data leaves this machine
        </div>
        <h1 className="text-4xl md:text-5xl font-semibold text-primary tracking-tight leading-tight max-w-3xl mx-auto">
          AI-assisted liver tumour segmentation,
          <br className="hidden md:block" /> fused and vessel-aware.
        </h1>
        <p className="mt-4 md:mt-6 text-base md:text-lg text-ink-muted max-w-2xl mx-auto leading-relaxed">
          Upload an abdominal CT volume to run the full Hepalys pipeline: SegFormer + UNet++ fusion, geometric refinement, and tumour-to-vessel distance.
        </p>
      </div>

      <Dropzone />

      <div className="mt-16 md:mt-24 grid md:grid-cols-3 gap-5">
        {FEATURES.map((f) => (
          <div key={f.title} className="card p-5">
            <div className="w-8 h-8 rounded-md bg-primary-50 border border-primary-100 flex items-center justify-center mb-3">
              <svg viewBox="0 0 24 24" className="w-4 h-4 text-primary" fill="none" stroke="currentColor" strokeWidth={2.2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M5 12l5 5L20 7" />
              </svg>
            </div>
            <h3 className="text-sm font-semibold text-ink leading-tight">{f.title}</h3>
            <p className="mt-1.5 text-[13px] text-ink-muted leading-relaxed">{f.body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
