"use client";

import React, { useEffect, useState } from "react";
import {
  FileText,
  Image as ImageIcon,
  Search,
  Sparkles,
  Stethoscope,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useToast } from "@/components/Toast";
import { API_BASE, apiGet, apiPost, apiUpload } from "@/lib/api";

interface SampleCase {
  case_id: string;
  title: string;
  text: string;
}

interface ExtractedEntity {
  text: string;
  category: string;
  assertion: "Present" | "Absent" | "Possible";
  severity?: string | null;
  evidence_span: string;
}

interface ClinicalAnalysisResp {
  analysis_id: string;
  entities: ExtractedEntity[];
  summary_counts: Record<string, number>;
  assertion_counts: Record<string, number>;
  severity_terms: string[];
  structured_form: {
    patient_age: string;
    age_evidence: string;
    gender: string;
    gender_evidence: string;
    main_diagnosis: string;
    diagnosis_evidence: string;
    symptoms: string[];
    symptoms_evidence: string;
    treatments: string[];
    treatments_evidence: string;
    outcome: string;
    outcome_evidence: string;
  };
  explanations: {
    confirmed_diagnoses: { condition: string; evidence: string; status: string }[];
    possible_explanations: {
      explanation: string;
      source: string;
      rationale: string;
      supporting_evidence: string[];
      missing_information: string[];
    }[];
    missing_information: string[];
    note: string;
  };
  processing_method: string;
  disclaimer: string;
  processing_duration_ms: number;
}

interface SimilarCaseResp {
  method: string;
  results: {
    case_id: string;
    title: string;
    text: string;
    similarity_score: number;
    matched_terms: string[];
    is_synthetic: boolean;
  }[];
}

interface ImageAnalysisResp {
  image_id: string;
  filename: string;
  image_type: string;
  predicted_category: string;
  generated_caption: string;
  confidence: number | null;
  width: number;
  height: number;
  color_mode: string;
  features: Record<string, number>;
  processing_method: string;
  non_diagnostic_notice: string;
  processing_duration_ms: number;
}

interface ImageTextMatchResp {
  query: string;
  results: {
    image_id: string;
    filename: string;
    label: string;
    caption: string;
    similarity_score: number;
    matched_keywords: string[];
    preview_url: string;
  }[];
  non_diagnostic_notice: string;
}

export default function InterpretationPage() {
  const { showToast } = useToast();
  const [tab, setTab] = useState<"text" | "cases" | "image">("text");
  const [samples, setSamples] = useState<SampleCase[]>([]);
  const [text, setText] = useState(
    "42-year-old male presents with acute fever and severe headache for 3 days, but denies chest pain. Prescribed acetaminophen; symptoms improved."
  );
  const [analysis, setAnalysis] = useState<ClinicalAnalysisResp | null>(null);
  const [caseQuery, setCaseQuery] = useState("fever cough shortness of breath denies chest pain");
  const [caseResults, setCaseResults] = useState<SimilarCaseResp | null>(null);
  const [imageAnalysis, setImageAnalysis] = useState<ImageAnalysisResp | null>(null);
  const [imgQuery, setImgQuery] = useState("grayscale thoracic chest radiograph");
  const [imgMatches, setImgMatches] = useState<ImageTextMatchResp | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiGet<{ cases: SampleCase[] }>("/api/clinical/samples")
      .then((d) => setSamples(d.cases))
      .catch(() => {});
  }, []);

  const handleAnalyzeText = async () => {
    if (!text.trim()) return;
    setLoading(true);
    try {
      const res = await apiPost<ClinicalAnalysisResp>("/api/clinical/analyze", { text });
      setAnalysis(res);
      showToast(`Extracted ${res.entities.length} clinical entities`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleTextFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const content = await file.text();
    setText(content);
    showToast(`Loaded clinical note from ${file.name}`, "info");
  };

  const handleSearchCases = async () => {
    if (!caseQuery.trim()) return;
    setLoading(true);
    try {
      const res = await apiPost<SimilarCaseResp>("/api/clinical/similar-cases", {
        query: caseQuery,
        top_k: 5,
      });
      setCaseResults(res);
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleUploadCases = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiUpload<{ added_count: number }>("/api/clinical/upload-cases", fd);
      showToast(`Added ${res.added_count} custom case(s) to search index`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyzeImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiUpload<ImageAnalysisResp>("/api/clinical/analyze-image", fd);
      setImageAnalysis(res);
      showToast(`Analysed ${res.filename}`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleImageTextMatch = async () => {
    if (!imgQuery.trim()) return;
    setLoading(true);
    try {
      const res = await apiPost<ImageTextMatchResp>("/api/clinical/image-text-match", {
        query: imgQuery,
        top_k: 5,
      });
      setImgMatches(res);
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell
      title="Module 2: Medical Data Interpretation & Attribute Assignment"
      subtitle="Extract clinical entities with assertion & severity detection, populate structured forms, search similar cases, and analyse medical images."
    >
      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setTab("text")}
          className={tab === "text" ? "btn-primary" : "btn-secondary"}
        >
          <Stethoscope className="w-4 h-4" />
          <span>Clinical Text & Form</span>
        </button>
        <button
          onClick={() => setTab("cases")}
          className={tab === "cases" ? "btn-primary" : "btn-secondary"}
        >
          <Search className="w-4 h-4" />
          <span>Similar Case Search</span>
        </button>
        <button
          onClick={() => setTab("image")}
          className={tab === "image" ? "btn-primary" : "btn-secondary"}
        >
          <ImageIcon className="w-4 h-4" />
          <span>Image Description & Matching</span>
        </button>
      </div>

      {/* Tab 1: Clinical Text */}
      {tab === "text" && (
        <div className="space-y-6">
          <div className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white">Clinical Note Input</h2>
                <p className="text-xs text-slate-400">
                  Select a synthetic demonstration case, upload a .txt file, or paste your own clinical text.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  onChange={(e) => {
                    const found = samples.find((s) => s.case_id === e.target.value);
                    if (found) setText(found.text);
                  }}
                  defaultValue=""
                  className="bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-slate-200"
                >
                  <option value="" disabled>
                    Load Synthetic Case (10 available)...
                  </option>
                  {samples.map((s) => (
                    <option key={s.case_id} value={s.case_id}>
                      {s.case_id}: {s.title}
                    </option>
                  ))}
                </select>
                <label className="btn-secondary cursor-pointer">
                  <Upload className="w-4 h-4" />
                  <span>Upload .txt</span>
                  <input type="file" accept=".txt" onChange={handleTextFileUpload} className="hidden" />
                </label>
              </div>
            </div>

            <textarea
              rows={5}
              value={text}
              onChange={(e) => setText(e.target.value)}
              className="input-field font-mono text-xs leading-relaxed"
              placeholder="Paste clinical note here..."
            />

            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-400">
                Supports Assertion (Present / Absent / Possible) & Severity (Mild / Moderate / Severe / Acute / Chronic)
              </span>
              <button onClick={handleAnalyzeText} disabled={loading} className="btn-primary">
                <Sparkles className="w-4 h-4" />
                <span>{loading ? "Analysing..." : "Analyse Clinical Text"}</span>
              </button>
            </div>
          </div>

          {analysis && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Entities & Assertions */}
              <div className="glass-card p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-semibold text-white">
                    Extracted Entities ({analysis.entities.length})
                  </h3>
                  <span className="text-xs text-slate-400">{analysis.processing_duration_ms} ms</span>
                </div>

                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                    Present: {analysis.assertion_counts.Present || 0}
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-300 border border-rose-500/30">
                    Absent: {analysis.assertion_counts.Absent || 0}
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Possible: {analysis.assertion_counts.Possible || 0}
                  </span>
                  {analysis.severity_terms.length > 0 && (
                    <span className="px-2.5 py-1 rounded-lg bg-blue-500/15 text-blue-300 border border-blue-500/30">
                      Severity: {analysis.severity_terms.join(", ")}
                    </span>
                  )}
                </div>

                <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                  {analysis.entities.map((ent, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-start justify-between gap-3 text-xs"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-white">{ent.text}</span>
                          <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase text-[10px]">
                            {ent.category}
                          </span>
                          {ent.severity && (
                            <span className="px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 text-[10px]">
                              {ent.severity}
                            </span>
                          )}
                        </div>
                        <p className="text-slate-400 mt-1 italic">&ldquo;{ent.evidence_span}&rdquo;</p>
                      </div>
                      <span
                        className={`shrink-0 px-2.5 py-1 rounded-full text-[11px] font-semibold ${
                          ent.assertion === "Present"
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            : ent.assertion === "Absent"
                            ? "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                            : "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                        }`}
                      >
                        {ent.assertion}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Structured Medical Form */}
              <div className="glass-card p-5 space-y-4">
                <h3 className="text-base font-semibold text-white">Structured Medical Form Extraction</h3>
                <div className="space-y-2.5 text-xs">
                  {[
                    { label: "Patient Age", val: analysis.structured_form.patient_age, ev: analysis.structured_form.age_evidence },
                    { label: "Gender", val: analysis.structured_form.gender, ev: analysis.structured_form.gender_evidence },
                    { label: "Main Diagnosis", val: analysis.structured_form.main_diagnosis, ev: analysis.structured_form.diagnosis_evidence },
                    { label: "Symptoms", val: analysis.structured_form.symptoms.join(", "), ev: analysis.structured_form.symptoms_evidence },
                    { label: "Treatments", val: analysis.structured_form.treatments.join(", "), ev: analysis.structured_form.treatments_evidence },
                    { label: "Outcome", val: analysis.structured_form.outcome, ev: analysis.structured_form.outcome_evidence },
                  ].map((item) => (
                    <div key={item.label} className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-slate-400 font-medium">{item.label}</span>
                        <span className={item.val === "Not stated" ? "text-slate-500 italic" : "text-emerald-300 font-semibold"}>
                          {item.val}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500">Evidence: {item.ev}</p>
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-slate-500">{analysis.processing_method}</p>
              </div>
            </div>
          )}

          {analysis && analysis.explanations && (
            <div className="glass-card p-5 space-y-4">
              <div>
                <h3 className="text-base font-semibold text-white">
                  Confirmed Diagnoses vs. Possible Medical Explanations
                </h3>
                <p className="text-xs text-slate-400">{analysis.explanations.note}</p>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
                {/* Confirmed Diagnoses */}
                <div className="p-4 rounded-xl bg-slate-950/60 border border-emerald-500/25 space-y-2">
                  <p className="font-semibold text-emerald-300">
                    Confirmed / Explicitly Stated ({analysis.explanations.confirmed_diagnoses.length})
                  </p>
                  {analysis.explanations.confirmed_diagnoses.length === 0 ? (
                    <p className="text-slate-500 italic">None explicitly stated as confirmed in input.</p>
                  ) : (
                    analysis.explanations.confirmed_diagnoses.map((c, i) => (
                      <div key={i} className="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800 space-y-1">
                        <p className="font-semibold text-white">{c.condition}</p>
                        <p className="text-slate-400 italic">Evidence: &ldquo;{c.evidence}&rdquo;</p>
                      </div>
                    ))
                  )}
                </div>

                {/* Possible Explanations */}
                <div className="p-4 rounded-xl bg-slate-950/60 border border-amber-500/25 space-y-2">
                  <p className="font-semibold text-amber-300">
                    Possible Explanations ({analysis.explanations.possible_explanations.length})
                  </p>
                  {analysis.explanations.possible_explanations.length === 0 ? (
                    <p className="text-slate-500 italic">No differential patterns matched from input.</p>
                  ) : (
                    analysis.explanations.possible_explanations.map((p, i) => (
                      <div key={i} className="p-2.5 rounded-lg bg-slate-900/80 border border-slate-800 space-y-1">
                        <p className="font-semibold text-white">{p.explanation}</p>
                        <p className="text-slate-300">{p.rationale}</p>
                        <p className="text-slate-400">
                          Evidence: {p.supporting_evidence.map((s) => `"${s}"`).join("; ")}
                        </p>
                        <p className="text-amber-300/90">
                          Missing to confirm: {p.missing_information.join(", ")}
                        </p>
                      </div>
                    ))
                  )}
                </div>

                {/* Missing Information */}
                <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-700 space-y-2">
                  <p className="font-semibold text-blue-300">
                    Missing Clinical Information ({analysis.explanations.missing_information.length})
                  </p>
                  {analysis.explanations.missing_information.length === 0 ? (
                    <p className="text-emerald-400">Key clinical attributes were provided.</p>
                  ) : (
                    <ul className="list-disc list-inside space-y-1 text-slate-300">
                      {analysis.explanations.missing_information.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Similar Case Search */}
      {tab === "cases" && (
        <div className="space-y-6">
          <div className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white">Similar Medical Case Search</h2>
                <p className="text-xs text-slate-400">
                  Searches across the 10 synthetic demonstration cases and any custom cases you upload.
                </p>
              </div>
              <label className="btn-secondary cursor-pointer">
                <Upload className="w-4 h-4" />
                <span>Upload Cases (.csv/.json/.txt)</span>
                <input type="file" accept=".csv,.json,.txt" onChange={handleUploadCases} className="hidden" />
              </label>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
              <input
                type="text"
                value={caseQuery}
                onChange={(e) => setCaseQuery(e.target.value)}
                className="input-field flex-1"
                placeholder="Describe symptoms, diagnosis, or clinical presentation..."
              />
              <button onClick={handleSearchCases} disabled={loading} className="btn-primary shrink-0">
                <Search className="w-4 h-4" />
                <span>Find Similar Cases</span>
              </button>
            </div>
          </div>

          {caseResults && (
            <div className="space-y-3">
              <p className="text-xs text-slate-400">Method: {caseResults.method}</p>
              {caseResults.results.map((c) => (
                <div key={c.case_id} className="glass-card p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileText className="w-4 h-4 text-emerald-400" />
                      <span className="font-semibold text-sm text-white">{c.title}</span>
                      {c.is_synthetic && (
                        <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px] font-semibold">
                          SYNTHETIC
                        </span>
                      )}
                    </div>
                    <span className="text-xs font-semibold text-emerald-400">
                      Similarity: {(c.similarity_score * 100).toFixed(1)}%
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">{c.text}</p>
                  {c.matched_terms.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {c.matched_terms.map((t) => (
                        <span key={t} className="px-2 py-0.5 rounded bg-blue-500/15 text-blue-300 text-[10px]">
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Medical Image Description & Image-Text Matching */}
      {tab === "image" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Image Upload & Caption */}
            <div className="glass-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-white">Medical Image Description</h2>
                  <p className="text-xs text-slate-400">Upload JPG, JPEG, PNG, or BMP for visual analysis.</p>
                </div>
                <label className="btn-primary cursor-pointer">
                  <Upload className="w-4 h-4" />
                  <span>Upload Image</span>
                  <input type="file" accept=".jpg,.jpeg,.png,.bmp" onChange={handleAnalyzeImage} className="hidden" />
                </label>
              </div>

              {imageAnalysis ? (
                <div className="space-y-3 text-xs">
                  <div className="flex gap-4 items-start">
                    <img
                      src={`${API_BASE}/api/clinical/image/${imageAnalysis.image_id}`}
                      alt={imageAnalysis.filename}
                      className="w-28 h-28 object-cover rounded-xl border border-slate-700 bg-slate-950 shrink-0"
                    />
                    <div className="space-y-1.5">
                      <p className="text-sm font-semibold text-white">{imageAnalysis.predicted_category}</p>
                      <p className="text-emerald-300">{imageAnalysis.image_type}</p>
                      <p className="text-slate-400">
                        {imageAnalysis.width}&times;{imageAnalysis.height} · {imageAnalysis.color_mode} ·{" "}
                        {imageAnalysis.confidence !== null
                          ? `Confidence: ${(imageAnalysis.confidence * 100).toFixed(1)}%`
                          : "Confidence: N/A (heuristic)"}
                      </p>
                    </div>
                  </div>
                  <p className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 text-slate-200">
                    {imageAnalysis.generated_caption}
                  </p>
                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-200">
                    {imageAnalysis.non_diagnostic_notice}
                  </div>
                </div>
              ) : (
                <div className="p-8 text-center text-xs text-slate-400 border border-dashed border-slate-700 rounded-xl">
                  Upload a medical image to view category, caption, and computed visual features.
                </div>
              )}
            </div>

            {/* Image-Text Matching */}
            <div className="glass-card p-5 space-y-4">
              <div>
                <h2 className="text-base font-semibold text-white">Image-Text Matching</h2>
                <p className="text-xs text-slate-400">
                  Enter a clinical sentence to retrieve the closest matching uploaded or sample images.
                </p>
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={imgQuery}
                  onChange={(e) => setImgQuery(e.target.value)}
                  className="input-field flex-1"
                  placeholder="e.g., chest radiograph or pigmented skin lesion..."
                />
                <button onClick={handleImageTextMatch} disabled={loading} className="btn-primary shrink-0">
                  <Search className="w-4 h-4" />
                  <span>Match</span>
                </button>
              </div>

              {imgMatches && (
                <div className="space-y-2.5 max-h-72 overflow-y-auto">
                  {imgMatches.results.length === 0 ? (
                    <p className="text-xs text-slate-400">
                      No images uploaded yet. Upload an image here or load sample images in Module 3 first.
                    </p>
                  ) : (
                    imgMatches.results.map((m) => (
                      <div key={m.image_id} className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center gap-3 text-xs">
                        {m.preview_url && (
                          <img
                            src={`${API_BASE}${m.preview_url}`}
                            alt={m.filename}
                            className="w-12 h-12 rounded-lg object-cover border border-slate-700 shrink-0"
                          />
                        )}
                        <div className="flex-1 min-w-0">
                          <p className="font-semibold text-white truncate">{m.filename}</p>
                          <p className="text-slate-400 truncate">{m.label}</p>
                        </div>
                        <span className="text-emerald-400 font-semibold shrink-0">
                          {(m.similarity_score * 100).toFixed(1)}%
                        </span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
