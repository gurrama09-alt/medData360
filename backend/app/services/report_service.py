from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict

from fpdf import FPDF

from app.config import PLATFORM_DISCLAIMER
from app.state import state


def build_unified_report() -> Dict[str, Any]:
    stats = state.get_dashboard_stats()
    last_anon = state.last_anonymisation
    last_clinical = list(state.clinical_analyses.values())[-1] if state.clinical_analyses else None
    last_readiness = state.last_readiness

    total_duration_ms = sum(a.duration_ms for a in state.activities)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "platform": "MedData360",
        "disclaimer": PLATFORM_DISCLAIMER,
        "dataset_information": {
            "datasets_loaded": len(state.datasets),
            "dataset_names": [d["filename"] for d in state.datasets.values()],
            "images_in_inventory": len(state.integration_images),
            "clinical_analyses_run": len(state.clinical_analyses),
        },
        "processing_statistics": stats,
        "privacy_analysis": last_anon,
        "clinical_extraction_results": last_clinical,
        "image_quality_and_readiness": last_readiness,
        "total_processing_duration_ms": round(total_duration_ms, 2),
    }


def export_unified_report_csv(report: Dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric", "Value"])

    writer.writerow(["Platform", "Generated At", report["generated_at"]])
    writer.writerow(["Platform", "Disclaimer", report["disclaimer"]])
    writer.writerow(["Processing", "Total Duration (ms)", report["total_processing_duration_ms"]])

    stats = report["processing_statistics"]
    for k, v in stats.items():
        if k != "recent_activities":
            writer.writerow(["Dashboard Stats", k, v])

    priv = report.get("privacy_analysis")
    if priv:
        ver = priv.get("verification", {})
        util = priv.get("utility", {})
        writer.writerow(["Privacy", "k-anonymity satisfied", f"{ver.get('k_satisfied')} (min_k={ver.get('actual_min_k')})"])
        writer.writerow(["Privacy", "l-diversity satisfied", f"{ver.get('l_satisfied')} (min_l={ver.get('actual_min_l')})"])
        writer.writerow(["Privacy", "t-closeness satisfied", f"{ver.get('t_satisfied')} (max_t={ver.get('actual_max_t')})"])
        writer.writerow(["Privacy", "Retention (%)", util.get("retention_pct")])

    clin = report.get("clinical_extraction_results")
    if clin:
        writer.writerow(["Clinical NLP", "Entities Extracted", len(clin.get("entities", []))])
        writer.writerow(["Clinical NLP", "Assertions", clin.get("assertion_counts")])
        writer.writerow(["Clinical NLP", "Main Diagnosis", clin.get("structured_form", {}).get("main_diagnosis")])

    ready = report.get("image_quality_and_readiness")
    if ready:
        writer.writerow(["AI Readiness", "Valid Images (%)", ready.get("valid_image_pct")])
        writer.writerow(["AI Readiness", "Corrupted Images", ready.get("corrupted_images")])
        writer.writerow(["AI Readiness", "Duplicate Images", ready.get("total_duplicate_images")])
        writer.writerow(["AI Readiness", "Readiness Score (%)", ready.get("readiness_score")])
        writer.writerow(["AI Readiness", "Leakage Verified", ready.get("leakage_verified")])

    return buf.getvalue().encode("utf-8")


def export_unified_report_pdf(report: Dict[str, Any]) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(15, 35, 70)
    pdf.cell(0, 10, "MedData360 - Unified Intelligence Report", ln=True)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 100, 115)
    pdf.cell(0, 6, f"Generated: {report['generated_at']} | Total Processing Time: {report['total_processing_duration_ms']} ms", ln=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 4.5, report["disclaimer"])
    pdf.ln(4)

    def section_header(title: str) -> None:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(15, 76, 129)
        pdf.cell(0, 8, title, ln=True)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(30, 30, 30)

    stats = report["processing_statistics"]
    section_header("1. Platform Summary")
    pdf.cell(0, 6, f"Datasets Processed: {stats['total_datasets_processed']} | Records Analysed: {stats['total_records_analysed']}", ln=True)
    pdf.cell(0, 6, f"Privacy Risk Reduction: {stats['privacy_risk_reduction_pct']}% | Entities Extracted: {stats['medical_entities_extracted']}", ln=True)
    pdf.cell(0, 6, f"Images Processed: {stats['images_processed']} | Duplicates Detected: {stats['duplicate_images_detected']} | AI Readiness: {stats['ai_readiness_score']}%", ln=True)
    pdf.ln(3)

    section_header("2. Medical Data Privacy & Anonymisation")
    priv = report.get("privacy_analysis")
    if priv:
        ver = priv["verification"]
        util = priv["utility"]
        pdf.cell(0, 6, f"Original Risk: {priv['original_risk']['reidentification_risk_score']} ({priv['original_risk']['reidentification_risk_level']}) -> Anonymised Risk: {priv['anonymised_risk']['reidentification_risk_score']} ({priv['anonymised_risk']['reidentification_risk_level']})", ln=True)
        pdf.cell(0, 6, f"k-Anonymity (k={ver['k_requested']}): {'SATISFIED' if ver['k_satisfied'] else 'NOT SATISFIED'} (actual min k={ver['actual_min_k']})", ln=True)
        pdf.cell(0, 6, f"l-Diversity (l={ver['l_requested']}): {ver['l_satisfied']} (min l={ver['actual_min_l']}) | t-Closeness (t<={ver['t_threshold']}): {ver['t_satisfied']} (max t={ver['actual_max_t']})", ln=True)
        pdf.cell(0, 6, f"Utility: {util['records_retained']} retained, {util['records_suppressed']} suppressed ({util['retention_pct']}% retention)", ln=True)
    else:
        pdf.cell(0, 6, "No anonymisation run recorded yet.", ln=True)
    pdf.ln(3)

    section_header("3. Clinical Interpretation & Attribute Assignment")
    clin = report.get("clinical_extraction_results")
    if clin:
        form = clin["structured_form"]
        pdf.cell(0, 6, f"Entities Extracted: {len(clin['entities'])} | Assertions: {clin['assertion_counts']}", ln=True)
        pdf.cell(0, 6, f"Age: {form['patient_age']} | Gender: {form['gender']} | Main Diagnosis: {form['main_diagnosis']}", ln=True)
        pdf.multi_cell(0, 5.5, f"Symptoms: {', '.join(form['symptoms'])} | Treatments: {', '.join(form['treatments'])}")
    else:
        pdf.cell(0, 6, "No clinical text analysis recorded yet.", ln=True)
    pdf.ln(3)

    section_header("4. Medical Image Integration & AI/ML Readiness")
    ready = report.get("image_quality_and_readiness")
    if ready:
        pdf.cell(0, 6, f"Total Images: {ready['total_images']} | Valid: {ready['valid_images']} ({ready['valid_image_pct']}%) | Corrupted: {ready['corrupted_images']}", ln=True)
        pdf.cell(0, 6, f"Duplicates: {ready['total_duplicate_images']} (exact={ready['exact_duplicates']}, near={ready['near_duplicates']})", ln=True)
        pdf.cell(0, 6, f"Readiness Score: {ready['readiness_score']}% | Leakage Verified: {ready['leakage_verified']}", ln=True)
    else:
        pdf.cell(0, 6, "No image readiness analysis recorded yet.", ln=True)

    return bytes(pdf.output())
