"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Lock,
  Play,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Upload,
  UserPlus,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useToast } from "@/components/Toast";
import { API_BASE, apiPost, apiUpload } from "@/lib/api";

type ColumnRole = "direct_identifier" | "quasi_identifier" | "sensitive" | "other";

interface ClassificationItem {
  column: string;
  role: ColumnRole;
  confidence: number;
  reason: string;
}

interface UploadResp {
  dataset_id: string;
  filename: string;
  format: string;
  row_count: number;
  columns: string[];
  preview: Record<string, unknown>[];
  classifications: ClassificationItem[];
  is_synthetic_sample: boolean;
}

interface RiskResp {
  dataset_id: string;
  record_count: number;
  quasi_identifiers: string[];
  unique_qid_combinations: number;
  unique_records_count: number;
  unique_records_pct: number;
  min_group_size: number;
  max_group_size: number;
  avg_group_size: number;
  reidentification_risk_level: string;
  reidentification_risk_score: number;
  group_size_distribution: { bucket: string; count: number }[];
}

interface AnonymiseResp {
  dataset_id: string;
  original_risk: RiskResp;
  anonymised_risk: RiskResp;
  verification: {
    k_requested: number;
    k_satisfied: boolean;
    actual_min_k: number;
    l_requested: number;
    l_satisfied: boolean | null;
    actual_min_l: number | null;
    t_threshold: number;
    t_satisfied: boolean | null;
    actual_max_t: number | null;
    sensitive_column_checked: string | null;
    notes: string[];
  };
  utility: {
    records_retained: number;
    records_suppressed: number;
    retention_pct: number;
    missing_values_original: number;
    missing_values_anonymised: number;
    age_distribution: { label: string; original: number; anonymised: number }[];
    diagnosis_distribution: { label: string; original: number; anonymised: number }[];
    mean_numeric_shift: Record<string, number>;
  };
  preview_anonymised: Record<string, unknown>[];
  removed_columns: string[];
  generalised_columns: string[];
  compliance_note: string;
  processing_duration_ms: number;
}

export default function PrivacyPage() {
  const { showToast } = useToast();
  const [dataset, setDataset] = useState<UploadResp | null>(null);
  const [selectedCols, setSelectedCols] = useState<string[]>([]);
  const [roles, setRoles] = useState<Record<string, ColumnRole>>({});
  const [risk, setRisk] = useState<RiskResp | null>(null);
  const [anonResult, setAnonResult] = useState<AnonymiseResp | null>(null);
  const [loading, setLoading] = useState(false);

  // Direct Patient Details Entry
  const [showEntry, setShowEntry] = useState(false);
  const [entryMode, setEntryMode] = useState<"form" | "paste">("form");
  const [patientRows, setPatientRows] = useState([
    {
      name: "",
      date_of_birth: "",
      age: "",
      gender: "Male",
      zip_code: "",
      address: "",
      phone: "",
      email: "",
      diagnosis: "",
      bmi: "",
      condition: "",
    },
  ]);
  const [pasteText, setPasteText] = useState("");

  // Anonymisation parameters
  const [kValue, setKValue] = useState(3);
  const [lValue, setLValue] = useState(2);
  const [tThreshold, setTThreshold] = useState(0.5);
  const [ageBinSize, setAgeBinSize] = useState(10);
  const [zipPrefix, setZipPrefix] = useState(3);
  const [suppressOutliers, setSuppressOutliers] = useState(true);

  const applyDataset = (res: UploadResp) => {
    setDataset(res);
    setSelectedCols(res.columns);
    const map: Record<string, ColumnRole> = {};
    res.classifications.forEach((c) => {
      map[c.column] = c.role;
    });
    setRoles(map);
    setRisk(null);
    setAnonResult(null);
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiUpload<UploadResp>("/api/privacy/upload", fd);
      applyDataset(res);
      showToast(`Loaded ${res.filename} (${res.row_count} records)`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleAssessRisk = async () => {
    if (!dataset) return;
    setLoading(true);
    try {
      const res = await apiPost<RiskResp>("/api/privacy/risk", {
        dataset_id: dataset.dataset_id,
        selected_columns: selectedCols,
        classifications: roles,
      });
      setRisk(res);
      showToast(`Risk assessed: ${res.reidentification_risk_level}`, "info");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleAnonymise = async () => {
    if (!dataset) return;
    setLoading(true);
    try {
      const res = await apiPost<AnonymiseResp>("/api/privacy/anonymise", {
        dataset_id: dataset.dataset_id,
        k_value: kValue,
        l_value: lValue,
        t_threshold: tThreshold,
        age_bin_size: ageBinSize,
        zip_prefix_length: zipPrefix,
        suppress_outliers: suppressOutliers,
        selected_columns: selectedCols,
        classifications: roles,
      });
      setAnonResult(res);
      setRisk(res.original_risk);
      showToast(
        res.verification.k_satisfied
          ? `Anonymisation verified (k=${kValue})`
          : `Anonymisation completed — k=${kValue} not fully satisfied`,
        res.verification.k_satisfied ? "success" : "info"
      );
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const toggleCol = (col: string) => {
    setSelectedCols((prev) => (prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]));
  };

  const downloadFile = async (url: string, filename: string) => {
    try {
      const resp = await fetch(url);
      if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
      const blob = await resp.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(objUrl);
      showToast(`Downloaded ${filename}`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    }
  };

  const handleSubmitPatientDetails = async (andAnonymise: boolean) => {
    setLoading(true);
    try {
      let uploadRes: UploadResp;
      if (entryMode === "paste") {
        const trimmed = pasteText.trim();
        if (!trimmed) throw new Error("Paste CSV or JSON patient details first.");
        const isJson = trimmed.startsWith("{") || trimmed.startsWith("[");
        const blob = new Blob([trimmed], { type: isJson ? "application/json" : "text/csv" });
        const fd = new FormData();
        fd.append("file", blob, isJson ? "pasted_patients.json" : "pasted_patients.csv");
        uploadRes = await apiUpload<UploadResp>("/api/privacy/upload", fd);
      } else {
        const cleaned = patientRows
          .map((r) => {
            const obj: Record<string, unknown> = {};
            Object.entries(r).forEach(([k, v]) => {
              if (String(v).trim() !== "") {
                obj[k] = k === "age" || k === "bmi" ? Number(v) : v;
              }
            });
            return obj;
          })
          .filter((r) => Object.keys(r).length > 0);
        if (cleaned.length === 0) throw new Error("Enter at least one patient field.");
        uploadRes = await apiPost<UploadResp>("/api/privacy/submit-records", {
          records: cleaned,
          filename: "entered_patient_details.json",
        });
      }

      applyDataset(uploadRes);
      setShowEntry(false);

      if (andAnonymise) {
        const roleMap: Record<string, ColumnRole> = {};
        uploadRes.classifications.forEach((c) => {
          roleMap[c.column] = c.role;
        });
        const useSuppress = uploadRes.row_count >= kValue ? suppressOutliers : false;
        if (uploadRes.row_count < kValue) {
          setSuppressOutliers(false);
        }
        const anon = await apiPost<AnonymiseResp>("/api/privacy/anonymise", {
          dataset_id: uploadRes.dataset_id,
          k_value: kValue,
          l_value: lValue,
          t_threshold: tThreshold,
          age_bin_size: ageBinSize,
          zip_prefix_length: zipPrefix,
          suppress_outliers: useSuppress,
          selected_columns: uploadRes.columns,
          classifications: roleMap,
        });
        setAnonResult(anon);
        setRisk(anon.original_risk);
        showToast("Patient details anonymised and ready to download", "success");
      } else {
        showToast(`Loaded ${uploadRes.row_count} patient record(s)`, "success");
      }
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell
      title="Module 1: Medical Data Anonymisation & Privacy"
      subtitle="Upload CSV, JSON, or FHIR records to classify identifiers, assess re-identification risk, and verify k-anonymity / l-diversity / t-closeness."
    >
      {/* Upload & Sample Bar */}
      <div className="glass-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="btn-primary cursor-pointer">
            <Upload className="w-4 h-4" />
            <span>Upload CSV / JSON / FHIR</span>
            <input type="file" accept=".csv,.json" onChange={handleUpload} className="hidden" />
          </label>
          <button onClick={() => setShowEntry((v) => !v)} className="btn-secondary">
            <UserPlus className="w-4 h-4 text-blue-400" />
            <span>{showEntry ? "Hide Patient Form" : "Enter Patient Details"}</span>
          </button>
        </div>

        {dataset && (
          <div className="flex items-center gap-2 text-xs text-slate-300 bg-slate-800/70 px-3 py-1.5 rounded-xl border border-slate-700">
            <FileSpreadsheet className="w-4 h-4 text-emerald-400" />
            <span className="font-medium">{dataset.filename}</span>
            <span className="text-slate-400">· {dataset.row_count} rows · {dataset.format.toUpperCase()}</span>
            {dataset.is_synthetic_sample && (
              <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 text-[10px] font-semibold">
                SYNTHETIC
              </span>
            )}
          </div>
        )}
      </div>

      {/* Direct Patient Details Entry Panel */}
      {showEntry && (
        <div className="glass-card p-5 space-y-4 border-blue-500/30">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-white">Enter or Paste Patient Details</h2>
              <p className="text-xs text-slate-400">
                Enter one or more patient records directly, or paste CSV/JSON/FHIR text to anonymise and download.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setEntryMode("form")}
                className={entryMode === "form" ? "btn-primary py-1.5 px-3 text-xs" : "btn-secondary py-1.5 px-3 text-xs"}
              >
                Patient Form
              </button>
              <button
                onClick={() => setEntryMode("paste")}
                className={entryMode === "paste" ? "btn-primary py-1.5 px-3 text-xs" : "btn-secondary py-1.5 px-3 text-xs"}
              >
                Paste CSV / JSON
              </button>
            </div>
          </div>

          {entryMode === "form" ? (
            <div className="space-y-3">
              {patientRows.map((row, idx) => (
                <div key={idx} className="p-3.5 rounded-xl bg-slate-950/60 border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-emerald-300">Patient #{idx + 1}</span>
                    {patientRows.length > 1 && (
                      <button
                        onClick={() => setPatientRows((prev) => prev.filter((_, i) => i !== idx))}
                        className="text-rose-400 hover:text-rose-300 inline-flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" /> Remove
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5 text-xs">
                    <input
                      placeholder="Full Name"
                      value={row.name}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, name: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      type="date"
                      title="Date of Birth"
                      value={row.date_of_birth}
                      onChange={(e) =>
                        setPatientRows((prev) =>
                          prev.map((r, i) => (i === idx ? { ...r, date_of_birth: e.target.value } : r))
                        )
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      type="number"
                      placeholder="Age"
                      value={row.age}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, age: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <select
                      value={row.gender}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, gender: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    >
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                      <option value="Other">Other</option>
                    </select>
                    <input
                      placeholder="ZIP Code"
                      value={row.zip_code}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, zip_code: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      placeholder="Phone"
                      value={row.phone}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, phone: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      placeholder="Email"
                      value={row.email}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, email: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      placeholder="Address"
                      value={row.address}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, address: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      placeholder="Diagnosis"
                      value={row.diagnosis}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, diagnosis: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      type="number"
                      step="0.1"
                      placeholder="BMI"
                      value={row.bmi}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, bmi: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs"
                    />
                    <input
                      placeholder="Condition / Severity"
                      value={row.condition}
                      onChange={(e) =>
                        setPatientRows((prev) => prev.map((r, i) => (i === idx ? { ...r, condition: e.target.value } : r)))
                      }
                      className="input-field py-2 text-xs col-span-2 sm:col-span-2"
                    />
                  </div>
                </div>
              ))}
              <button
                onClick={() =>
                  setPatientRows((prev) => [
                    ...prev,
                    {
                      name: "",
                      date_of_birth: "",
                      age: "",
                      gender: "Male",
                      zip_code: "",
                      address: "",
                      phone: "",
                      email: "",
                      diagnosis: "",
                      bmi: "",
                      condition: "",
                    },
                  ])
                }
                className="btn-secondary text-xs py-1.5 px-3"
              >
                <Plus className="w-3.5 h-3.5" /> Add Another Patient
              </button>
            </div>
          ) : (
            <textarea
              rows={6}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              className="input-field font-mono text-xs"
              placeholder='Paste CSV (with headers) or JSON array, e.g. [{"name":"John Doe","age":45,"gender":"Male","zip_code":"10001","diagnosis":"Asthma"}]'
            />
          )}

          <div className="flex flex-wrap gap-2.5 justify-end">
            <button onClick={() => handleSubmitPatientDetails(false)} disabled={loading} className="btn-secondary">
              Load into Workspace
            </button>
            <button onClick={() => handleSubmitPatientDetails(true)} disabled={loading} className="btn-primary">
              <Play className="w-4 h-4" />
              <span>Anonymise Patient Details Now</span>
            </button>
          </div>
        </div>
      )}

      {!dataset ? (
        <div className="glass-card p-12 text-center space-y-3">
          <ShieldCheck className="w-12 h-12 text-emerald-400 mx-auto opacity-80" />
          <h2 className="text-lg font-semibold text-white">No Dataset Loaded</h2>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            Upload your own CSV, JSON, or FHIR-style JSON dataset, or click &ldquo;Enter Patient Details&rdquo; above to enter records directly for anonymisation and download.
          </p>
        </div>
      ) : (
        <>
          {/* Column Classification & Selection */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white">Column Selection & Classification</h2>
                <p className="text-xs text-slate-400">
                  Review auto-detected Direct Identifiers, Quasi-Identifiers, and Sensitive attributes. Override any role via dropdowns.
                </p>
              </div>
              <button onClick={handleAssessRisk} disabled={loading} className="btn-secondary">
                <ShieldAlert className="w-4 h-4 text-amber-400" />
                <span>Assess Privacy Risk</span>
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {dataset.columns.map((col) => {
                const checked = selectedCols.includes(col);
                const role = roles[col] || "other";
                return (
                  <div
                    key={col}
                    className={`p-3 rounded-xl border transition-all flex items-center justify-between gap-2 ${
                      checked
                        ? "bg-slate-900/70 border-slate-700"
                        : "bg-slate-950/40 border-slate-800/50 opacity-55"
                    }`}
                  >
                    <label className="flex items-center gap-2 min-w-0 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleCol(col)}
                        className="rounded border-slate-600 text-emerald-500 focus:ring-emerald-500"
                      />
                      <span className="text-xs font-medium text-slate-200 truncate">{col}</span>
                    </label>
                    <select
                      value={role}
                      onChange={(e) => setRoles((prev) => ({ ...prev, [col]: e.target.value as ColumnRole }))}
                      className="bg-slate-950 border border-slate-700 rounded-lg px-2 py-1 text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
                    >
                      <option value="direct_identifier">Direct ID</option>
                      <option value="quasi_identifier">Quasi-ID</option>
                      <option value="sensitive">Sensitive</option>
                      <option value="other">Other</option>
                    </select>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Dataset Preview */}
          <div className="glass-card p-5 space-y-3">
            <h2 className="text-base font-semibold text-white">Dataset Preview (Top {Math.min(50, dataset.preview.length)} rows)</h2>
            <div className="overflow-x-auto max-h-72 rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-900/90 text-slate-300 sticky top-0">
                  <tr>
                    {selectedCols.map((col) => (
                      <th key={col} className="px-3 py-2.5 font-semibold whitespace-nowrap border-b border-slate-800">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {dataset.preview.slice(0, 20).map((row, idx) => (
                    <tr key={idx} className="hover:bg-slate-800/30">
                      {selectedCols.map((col) => (
                        <td key={col} className="px-3 py-2 text-slate-300 whitespace-nowrap">
                          {String(row[col] ?? "")}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Anonymisation Controls */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-white">Anonymisation & Privacy Thresholds</h2>
                <p className="text-xs text-slate-400">
                  Removes direct identifiers, generalises DOB/age & ZIP codes, and enforces k-anonymity with optional outlier suppression.
                </p>
              </div>
              <button onClick={handleAnonymise} disabled={loading} className="btn-primary">
                <Play className="w-4 h-4" />
                <span>{loading ? "Processing..." : "Run Anonymisation & Verify"}</span>
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">k-Anonymity (k)</label>
                <input
                  type="number"
                  min={2}
                  max={25}
                  value={kValue}
                  onChange={(e) => setKValue(Number(e.target.value))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">l-Diversity (l)</label>
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={lValue}
                  onChange={(e) => setLValue(Number(e.target.value))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">t-Closeness (t)</label>
                <input
                  type="number"
                  step="0.05"
                  min={0.05}
                  max={1}
                  value={tThreshold}
                  onChange={(e) => setTThreshold(Number(e.target.value))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Age Bin Size</label>
                <input
                  type="number"
                  min={5}
                  max={25}
                  value={ageBinSize}
                  onChange={(e) => setAgeBinSize(Number(e.target.value))}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">ZIP Prefix Digits</label>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={zipPrefix}
                  onChange={(e) => setZipPrefix(Number(e.target.value))}
                  className="input-field"
                />
              </div>
              <div className="flex items-end pb-2">
                <label className="flex items-center gap-2 text-xs text-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={suppressOutliers}
                    onChange={(e) => setSuppressOutliers(e.target.checked)}
                    className="rounded border-slate-600 text-emerald-500"
                  />
                  <span>Suppress &lt; k</span>
                </label>
              </div>
            </div>
          </div>

          {/* Risk Assessment Result */}
          {risk && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="glass-card p-5 space-y-4">
                <h3 className="text-base font-semibold text-white">Pre-Anonymisation Risk Indicators</h3>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                    <span className="text-slate-400">Unique Records</span>
                    <p className="text-lg font-bold text-white mt-0.5">
                      {risk.unique_records_count} ({risk.unique_records_pct}%)
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                    <span className="text-slate-400">Risk Level</span>
                    <p className="text-lg font-bold text-amber-400 mt-0.5">
                      {risk.reidentification_risk_level} ({risk.reidentification_risk_score})
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                    <span className="text-slate-400">Unique QID Combos</span>
                    <p className="text-lg font-bold text-white mt-0.5">{risk.unique_qid_combinations}</p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                    <span className="text-slate-400">Group Size (Min / Avg)</span>
                    <p className="text-lg font-bold text-white mt-0.5">
                      {risk.min_group_size} / {risk.avg_group_size}
                    </p>
                  </div>
                </div>
              </div>

              <div className="glass-card p-5 space-y-3">
                <h3 className="text-base font-semibold text-white">Equivalence Class Size Distribution</h3>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={risk.group_size_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="bucket" stroke="#94a3b8" fontSize={12} />
                      <YAxis stroke="#94a3b8" fontSize={12} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                      <Bar dataKey="count" name="Groups" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {/* Anonymisation Verification & Utility */}
          {anonResult && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Verification */}
                <div className="glass-card p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-semibold text-white">Privacy Verification</h3>
                    <span className="text-xs text-slate-400">{anonResult.processing_duration_ms} ms</span>
                  </div>

                  <div className="space-y-2.5 text-xs">
                    <div className="flex items-center justify-between p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                      <span className="text-slate-300 font-medium">
                        k-Anonymity (target k={anonResult.verification.k_requested})
                      </span>
                      <span className="inline-flex items-center gap-1.5 font-semibold">
                        {anonResult.verification.k_satisfied ? (
                          <span className="text-emerald-400 inline-flex items-center gap-1">
                            <CheckCircle2 className="w-4 h-4" /> Verified (min k={anonResult.verification.actual_min_k})
                          </span>
                        ) : (
                          <span className="text-rose-400 inline-flex items-center gap-1">
                            <XCircle className="w-4 h-4" /> Not Satisfied (min k={anonResult.verification.actual_min_k})
                          </span>
                        )}
                      </span>
                    </div>

                    <div className="flex items-center justify-between p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                      <span className="text-slate-300 font-medium">
                        l-Diversity (target l={anonResult.verification.l_requested})
                      </span>
                      <span className="font-semibold">
                        {anonResult.verification.l_satisfied === null ? (
                          <span className="text-slate-400">Not Evaluated</span>
                        ) : anonResult.verification.l_satisfied ? (
                          <span className="text-emerald-400 inline-flex items-center gap-1">
                            <CheckCircle2 className="w-4 h-4" /> Verified (min l={anonResult.verification.actual_min_l})
                          </span>
                        ) : (
                          <span className="text-amber-400 inline-flex items-center gap-1">
                            <AlertTriangle className="w-4 h-4" /> Not Satisfied (min l={anonResult.verification.actual_min_l})
                          </span>
                        )}
                      </span>
                    </div>

                    <div className="flex items-center justify-between p-3 rounded-xl bg-slate-950/60 border border-slate-800">
                      <span className="text-slate-300 font-medium">
                        t-Closeness (threshold t&le;{anonResult.verification.t_threshold})
                      </span>
                      <span className="font-semibold">
                        {anonResult.verification.t_satisfied === null ? (
                          <span className="text-slate-400">Not Evaluated</span>
                        ) : anonResult.verification.t_satisfied ? (
                          <span className="text-emerald-400 inline-flex items-center gap-1">
                            <CheckCircle2 className="w-4 h-4" /> Verified (max t={anonResult.verification.actual_max_t})
                          </span>
                        ) : (
                          <span className="text-amber-400 inline-flex items-center gap-1">
                            <AlertTriangle className="w-4 h-4" /> Not Satisfied (max t={anonResult.verification.actual_max_t})
                          </span>
                        )}
                      </span>
                    </div>
                  </div>

                  <div className="p-3 rounded-xl bg-blue-500/10 border border-blue-500/25 text-xs text-blue-200 space-y-1">
                    <p className="font-semibold flex items-center gap-1.5">
                      <Lock className="w-3.5 h-3.5" /> Before &rarr; After Comparison
                    </p>
                    <p>
                      Risk Score: {anonResult.original_risk.reidentification_risk_score} ({anonResult.original_risk.reidentification_risk_level}) &rarr;{" "}
                      <span className="text-emerald-300 font-semibold">
                        {anonResult.anonymised_risk.reidentification_risk_score} ({anonResult.anonymised_risk.reidentification_risk_level})
                      </span>
                    </p>
                    <p>
                      Retained: {anonResult.utility.records_retained} / {anonResult.original_risk.record_count} ({anonResult.utility.retention_pct}%) · Suppressed: {anonResult.utility.records_suppressed}
                    </p>
                  </div>
                </div>

                {/* Exports & Compliance Note */}
                <div className="glass-card p-5 space-y-4 flex flex-col justify-between">
                  <div className="space-y-3">
                    <h3 className="text-base font-semibold text-white">Export Anonymised Outputs</h3>
                    <p className="text-xs text-slate-400">
                      Removed direct columns: {anonResult.removed_columns.join(", ") || "None"}
                      <br />
                      Generalised columns: {anonResult.generalised_columns.join(", ") || "None"}
                    </p>
                    <div className="flex flex-wrap gap-2.5 pt-1">
                      <button
                        onClick={() =>
                          downloadFile(
                            `${API_BASE}/api/privacy/export/${anonResult.dataset_id}/csv`,
                            `anonymised_${anonResult.dataset_id}.csv`
                          )
                        }
                        className="btn-primary"
                      >
                        <Download className="w-4 h-4" />
                        <span>Download Anonymised CSV</span>
                      </button>
                      <button
                        onClick={() =>
                          downloadFile(
                            `${API_BASE}/api/privacy/export/${anonResult.dataset_id}/json`,
                            `anonymised_${anonResult.dataset_id}.json`
                          )
                        }
                        className="btn-secondary"
                      >
                        <Download className="w-4 h-4" />
                        <span>Download Anonymised JSON</span>
                      </button>
                      <button
                        onClick={() =>
                          downloadFile(
                            `${API_BASE}/api/privacy/export/${anonResult.dataset_id}/report`,
                            `privacy_report_${anonResult.dataset_id}.json`
                          )
                        }
                        className="btn-secondary"
                      >
                        <Download className="w-4 h-4" />
                        <span>Privacy Report (JSON)</span>
                      </button>
                      <button
                        onClick={() =>
                          downloadFile(
                            `${API_BASE}/api/privacy/export/${anonResult.dataset_id}/comparison`,
                            `privacy_comparison_${anonResult.dataset_id}.csv`
                          )
                        }
                        className="btn-secondary"
                      >
                        <Download className="w-4 h-4" />
                        <span>Before/After CSV</span>
                      </button>
                    </div>
                  </div>

                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-200 leading-relaxed">
                    {anonResult.compliance_note}
                  </div>
                </div>
              </div>

              {/* Utility Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {anonResult.utility.age_distribution.length > 0 && (
                  <div className="glass-card p-5 space-y-3">
                    <h3 className="text-base font-semibold text-white">Utility Analysis: Age-Group Distribution (%)</h3>
                    <div className="h-60">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={anonResult.utility.age_distribution}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
                          <YAxis stroke="#94a3b8" fontSize={11} />
                          <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                          <Legend />
                          <Bar dataKey="original" name="Original %" fill="#60a5fa" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="anonymised" name="Anonymised %" fill="#10b981" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}

                {anonResult.utility.diagnosis_distribution.length > 0 && (
                  <div className="glass-card p-5 space-y-3">
                    <h3 className="text-base font-semibold text-white">Utility Analysis: Diagnosis Distribution (%)</h3>
                    <div className="h-60">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={anonResult.utility.diagnosis_distribution}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} />
                          <YAxis stroke="#94a3b8" fontSize={11} />
                          <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                          <Legend />
                          <Bar dataKey="original" name="Original %" fill="#60a5fa" radius={[4, 4, 0, 0]} />
                          <Bar dataKey="anonymised" name="Anonymised %" fill="#10b981" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </div>

              {/* Anonymised Preview Table */}
              <div className="glass-card p-5 space-y-3">
                <h3 className="text-base font-semibold text-white">Anonymised Dataset Preview</h3>
                <div className="overflow-x-auto max-h-64 rounded-xl border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-900/90 text-slate-300 sticky top-0">
                      <tr>
                        {Object.keys(anonResult.preview_anonymised[0] || {}).map((col) => (
                          <th key={col} className="px-3 py-2.5 font-semibold whitespace-nowrap border-b border-slate-800">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {anonResult.preview_anonymised.map((row, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/30">
                          {Object.values(row).map((val, cidx) => (
                            <td key={cidx} className="px-3 py-2 text-slate-300 whitespace-nowrap">
                              {String(val ?? "")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
