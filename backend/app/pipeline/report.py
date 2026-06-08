"""One-page PDF report — Hepalys-branded, ReportLab-based (pure Python)."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)


HEPALYS_PRIMARY = colors.HexColor("#0D3B4F")
HEPALYS_ACCENT = colors.HexColor("#1F6F8B")
HEPALYS_ALERT = colors.HexColor("#E8632A")
HEPALYS_BG = colors.HexColor("#F7F9FA")
HEPALYS_BORDER = colors.HexColor("#E2E8F0")
HEPALYS_INK = colors.HexColor("#0F172A")
HEPALYS_MUTED = colors.HexColor("#64748B")

DISCLAIMER = (
    "Research / AI-assisted segmentation support — not a diagnosis. "
    "Final interpretation remains the responsibility of the radiologist."
)


def _fmt(v, suffix="", n=1):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{n}f}{suffix}"
    return f"{v}{suffix}"


def build_report_pdf(*, job_id: str, filename: str, fusion_method: str,
                      tumour_volume_ml: float | None,
                      tumour_volume_mm3: float | None,
                      min_dist_mm: float | None,
                      mean_dist_mm: float | None,
                      risk_flag: bool,
                      mean_confidence: float | None,
                      n_tumour_slices: int,
                      stage_timings: dict[str, float],
                      hero_png_bytes: bytes | None,
                      logo_path: Path | None,
                      ) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=14 * mm,
        title=f"Hepalys report — {filename}",
        author="Hepalys",
    )

    styles = getSampleStyleSheet()
    style_h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName="Helvetica-Bold",
                              fontSize=18, textColor=HEPALYS_PRIMARY, spaceAfter=4)
    style_meta = ParagraphStyle("meta", parent=styles["Normal"], fontName="Helvetica",
                                 fontSize=9, textColor=HEPALYS_MUTED, leading=12)
    style_label = ParagraphStyle("label", parent=styles["Normal"], fontName="Helvetica",
                                  fontSize=8, textColor=HEPALYS_MUTED, leading=10)
    style_value = ParagraphStyle("value", parent=styles["Normal"], fontName="Helvetica-Bold",
                                  fontSize=14, textColor=HEPALYS_INK, leading=16)
    style_disclaimer = ParagraphStyle("disc", parent=styles["Normal"], fontName="Helvetica-Oblique",
                                       fontSize=8, textColor=HEPALYS_MUTED, leading=11)

    story: list = []

    # ── Header (logo + title) ────────────────────────────────────────────────
    header_cells = []
    if logo_path and Path(logo_path).is_file():
        try:
            header_cells.append(RLImage(str(logo_path), width=36 * mm, height=36 * mm,
                                         kind="proportional"))
        except Exception:
            header_cells.append(Paragraph("<b>HEPALYS</b>", style_h1))
    else:
        header_cells.append(Paragraph("<b>HEPALYS</b>", style_h1))

    title_block = [
        Paragraph("Hepalys Liver Tumour Detection — Report", style_h1),
        Paragraph(
            f"Scan: <b>{filename}</b> &nbsp;·&nbsp; "
            f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            style_meta,
        ),
        Paragraph(f"Job ID: <font face='Courier'>{job_id}</font>", style_meta),
        Paragraph(f"Fusion: <b>{fusion_method}</b>", style_meta),
    ]
    header_tbl = Table([[header_cells[0], title_block]], colWidths=[42 * mm, None])
    header_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 6 * mm))

    # ── Risk banner ──────────────────────────────────────────────────────────
    if min_dist_mm is None:
        banner_text = "Tumour–vessel distance: not yet computed"
        banner_bg = HEPALYS_BG
        banner_fg = HEPALYS_MUTED
    elif tumour_volume_mm3 is None or tumour_volume_mm3 == 0:
        banner_text = "No tumour detected"
        banner_bg = HEPALYS_BG
        banner_fg = HEPALYS_INK
    elif risk_flag:
        banner_text = f"CRITICAL — tumour within {min_dist_mm:.1f} mm of nearest vessel (< 20 mm)"
        banner_bg = HEPALYS_ALERT
        banner_fg = colors.white
    else:
        banner_text = f"SAFE — nearest vessel {min_dist_mm:.1f} mm away (≥ 20 mm)"
        banner_bg = HEPALYS_ACCENT
        banner_fg = colors.white

    banner = Table([[Paragraph(f"<b>{banner_text}</b>", ParagraphStyle(
        "bn", fontName="Helvetica-Bold", fontSize=11, textColor=banner_fg, leading=14))]],
                    colWidths=[None])
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), banner_bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    story.append(banner)
    story.append(Spacer(1, 5 * mm))

    # ── Metric cards ─────────────────────────────────────────────────────────
    def _card(label, value, sub=None):
        cell = [
            Paragraph(label.upper(), style_label),
            Spacer(1, 2),
            Paragraph(value, style_value),
        ]
        if sub:
            cell.append(Paragraph(sub, style_meta))
        return cell

    cards = [
        _card("Tumour volume",
              _fmt(tumour_volume_ml, " mL", 2),
              _fmt(tumour_volume_mm3, " mm³", 0) if tumour_volume_mm3 else None),
        _card("Min tumour–vessel distance", _fmt(min_dist_mm, " mm", 1)),
        _card("Mean tumour–vessel distance", _fmt(mean_dist_mm, " mm", 1)),
        _card("Mean confidence",
              _fmt(mean_confidence * 100 if mean_confidence else None, " %", 1)),
    ]
    card_tbl = Table([cards], colWidths=[None] * 4)
    card_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, HEPALYS_BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, HEPALYS_BORDER),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(card_tbl)
    story.append(Spacer(1, 5 * mm))

    # ── Hero slice ───────────────────────────────────────────────────────────
    if hero_png_bytes:
        story.append(Paragraph("Representative axial slice", style_label))
        story.append(Spacer(1, 2 * mm))
        img = RLImage(BytesIO(hero_png_bytes), width=160 * mm, height=160 * mm,
                       kind="proportional")
        story.append(img)
        story.append(Spacer(1, 4 * mm))

    # ── Stage timings ────────────────────────────────────────────────────────
    if stage_timings:
        story.append(Paragraph("Stage timings", style_label))
        rows = [["Stage", "Time (s)"]]
        for k, v in stage_timings.items():
            rows.append([k, f"{v:.2f}"])
        timings_tbl = Table(rows, colWidths=[80 * mm, 30 * mm])
        timings_tbl.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
            ("FONT", (0, 1), (-1, -1), "Helvetica", 8),
            ("TEXTCOLOR", (0, 0), (-1, 0), HEPALYS_MUTED),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, HEPALYS_BORDER),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(timings_tbl)

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(DISCLAIMER, style_disclaimer))

    doc.build(story)
    return buf.getvalue()
