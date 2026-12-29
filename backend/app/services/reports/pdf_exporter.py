"""Downloadable PDF feedback report generator using ReportLab."""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _is_actually_writable(directory: Path) -> bool:
    if not directory.exists():
        return False
    probe = directory / ".mis_write_probe"
    try:
        probe.write_bytes(b"")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _resolve_export_dir(fallback_dir: Path) -> Path:
    home = Path.home()
    for candidate in (home / "Downloads", home / "Documents"):
        if _is_actually_writable(candidate):
            return candidate
    fallback_dir.mkdir(parents=True, exist_ok=True)
    return fallback_dir


def _safe_slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")[:40] or "Session"


def export_session_pdf(analytics: dict[str, Any], *, fallback_dir: Path) -> dict[str, Any]:
    session = analytics["session"]
    report = analytics["report"]
    quiz = analytics["quiz_summary"]
    coding_subs = analytics["coding_submissions"]
    qa_items = analytics["annotated_qa"]
    gap = report.get("resume_jd_gap") or {}

    export_dir = _resolve_export_dir(fallback_dir)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"InterviewSimulator_Report_{_safe_slug(session['title'])}_{stamp}.pdf"
    out_path = export_dir / file_name

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "ReportSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#312e81"),
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
    )

    story: list[Any] = []
    story.append(Paragraph("Interview Simulator — Feedback Report", title_style))
    story.append(
        Paragraph(
            f"<b>{html.escape(session['title'])}</b> &nbsp;|&nbsp; Role: {html.escape(session['target_role'])} "
            f"&nbsp;|&nbsp; Difficulty: {html.escape(session['difficulty'].title())} "
            f"&nbsp;|&nbsp; Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            sub_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 10))

    # Unified Readiness Summary Table
    beh_str = (
        f"{report['behavior_pillar_score']:.1f} / 100"
        if report.get("behavior_pillar_score") is not None
        else "N/A (Camera Off)"
    )
    weights = analytics.get("weights_applied", {})
    table_data = [
        ["Metric", "Score", "Rubric Weight"],
        ["Overall Readiness Score", f"{report['overall_readiness_score']:.1f} / 100", "Unified"],
        ["Technical & Coding Accuracy", f"{report['technical_pillar_score']:.1f} / 100", f"{int(weights.get('technical', 0.45)*100)}%"],
        ["Communication & Delivery", f"{report['communication_pillar_score']:.1f} / 100", f"{int(weights.get('communication', 0.30)*100)}%"],
        ["Non-Verbal Behavior & Attitude", beh_str, f"{int(weights.get('behavior', 0.25)*100)}%"],
        ["Quiz Accuracy", f"{quiz['accuracy_pct']:.1f}%" if quiz.get("accuracy_pct") is not None else "—", "Technical blend"],
        ["Best Coding Score", f"{report['coding_score']:.1f}%" if report.get("coding_score") is not None else "—", "Technical blend"],
        ["Avg WPM / Total Fillers", f"{report.get('avg_wpm') or '—'} WPM / {report.get('total_fillers', 0)} fillers", "Delivery"],
    ]
    tbl = Table(table_data, colWidths=[2.9 * inch, 2.1 * inch, 1.8 * inch])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312e81")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#eef2ff")),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(tbl)

    # Actionable Recommendations
    story.append(Paragraph("Actionable Recommendations", h2_style))
    for i, rec in enumerate(report.get("recommendations") or [], start=1):
        story.append(Paragraph(f"{i}. {html.escape(rec)}", body_style))
        story.append(Spacer(1, 3))

    # Resume-to-JD Skill Gap Summary
    if gap and gap.get("match_pct") is not None:
        story.append(Paragraph("Resume vs. Job Description Skill Gap", h2_style))
        story.append(
            Paragraph(
                f"<b>Overall Match: {gap['match_pct']}%</b> — {html.escape(gap.get('summary', ''))}",
                body_style,
            )
        )
        if gap.get("matched_skills"):
            story.append(Paragraph(f"<b>Matched:</b> {html.escape(', '.join(gap['matched_skills']))}", body_style))
        if gap.get("missing_skills"):
            story.append(Paragraph(f"<b>Missing / Focus:</b> {html.escape(', '.join(gap['missing_skills']))}", body_style))

    # Annotated Q&A Transcript Highlights
    if qa_items:
        story.append(Paragraph("Annotated Q&amp;A Transcript Highlights", h2_style))
        for idx, q in enumerate(qa_items, start=1):
            resp = q.get("response")
            story.append(Paragraph(f"<b>Q{idx}.</b> {html.escape(q['prompt_text'])}", body_style))
            if resp:
                rendered_parts: list[str] = []
                for tok in resp.get("annotated_tokens") or [{"text": resp["transcript_text"], "kind": "normal"}]:
                    safe_txt = html.escape(tok["text"])
                    if tok["kind"] == "filler":
                        rendered_parts.append(f'<font color="#b45309"><b>{safe_txt}</b></font>')
                    elif tok["kind"] == "keyword":
                        rendered_parts.append(f'<font color="#047857"><b>{safe_txt}</b></font>')
                    else:
                        rendered_parts.append(safe_txt)
                story.append(Paragraph("<b>Answer:</b> " + "".join(rendered_parts), body_style))
                story.append(
                    Paragraph(
                        f"<i>Tech: {resp['technical_score']} | Comm: {resp['communication_score']} "
                        f"| Fillers: {resp['filler_count']} — {html.escape(resp['feedback_summary'])}</i>",
                        sub_style,
                    )
                )
            else:
                story.append(Paragraph("<i>(Not answered)</i>", sub_style))

    # Coding Submissions
    if coding_subs:
        story.append(Paragraph("Live Coding Challenge Summary", h2_style))
        for sub in coding_subs[:5]:
            story.append(
                Paragraph(
                    f"• <b>{html.escape(sub['challenge_title'])}</b> ({sub['language'].upper()}): "
                    f"{sub['passed_tests']}/{sub['total_tests']} tests ({sub['correctness_score']}%) "
                    f"— Est. {html.escape(sub.get('estimated_complexity') or '—')}",
                    body_style,
                )
            )

    doc.build(story)
    return {
        "pdf_path": str(out_path),
        "file_name": file_name,
        "size_bytes": out_path.stat().st_size,
    }
