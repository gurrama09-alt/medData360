"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Database,
  Download,
  FolderUp,
  GitBranch,
  Images,
  Sliders,
  Tags,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useToast } from "@/components/Toast";
import { API_BASE, apiDelete, apiGet, apiPost, apiUpload } from "@/lib/api";

interface ManifestItem {
  image_id: string;
  filename: string;
  storage_ref: string;
  label: string;
  snomed_code: string;
  icd_o_code: string;
  width: number;
  height: number;
  format: string;
  color_mode: string;
  file_size_bytes: number;
  is_corrupted: boolean;
  error?: string | null;
  duplicate_group_id?: string | null;
  standardised: boolean;
  standardised_size?: string | null;
  preview_url: string;
}

interface ReadinessReport {
  total_images: number;
  valid_images: number;
  corrupted_images: number;
  valid_image_pct: number;
  exact_duplicates: number;
  near_duplicates: number;
  total_duplicate_images: number;
  missing_labels_count: number;
  class_distribution: Record<string, number>;
  class_imbalance_ratio: number | null;
  standardisation_complete: boolean;
  standardised_count: number;
  label_mapping_complete: boolean;
  leakage_verified: boolean;
  readiness_score: number;
  checklist: { name: string; passed: boolean; detail: string }[];
  split_summary?: {
    train_count: number;
    val_count: number;
    test_count: number;
    total_valid: number;
    duplicate_groups_count: number;
    leakage_detected: boolean;
    leakage_details: string;
  } | null;
}

interface LabelEditRow {
  original_label: string;
  new_label: string;
  snomed_code: string;
  icd_o_code: string;
}

export default function IntegrationPage() {
  const { showToast } = useToast();
  const [manifest, setManifest] = useState<ManifestItem[]>([]);
  const [readiness, setReadiness] = useState<ReadinessReport | null>(null);
  const [loading, setLoading] = useState(false);

  // Standardisation config
  const [targetW, setTargetW] = useState(224);
  const [targetH, setTargetH] = useState(224);
  const [targetFmt, setTargetFmt] = useState<"PNG" | "JPEG">("PNG");
  const [convertRgb, setConvertRgb] = useState(true);

  // Split config
  const [trainRatio, setTrainRatio] = useState(0.7);
  const [valRatio, setValRatio] = useState(0.15);
  const [testRatio, setTestRatio] = useState(0.15);

  // Label management
  const [labelRows, setLabelRows] = useState<LabelEditRow[]>([]);

  const syncState = (items: ManifestItem[], rep: ReadinessReport) => {
    setManifest(items);
    setReadiness(rep);
    const seen = new Map<string, LabelEditRow>();
    items.forEach((it) => {
      if (!seen.has(it.label)) {
        seen.set(it.label, {
          original_label: it.label,
          new_label: it.label,
          snomed_code: it.snomed_code || "",
          icd_o_code: it.icd_o_code || "",
        });
      }
    });
    setLabelRows(Array.from(seen.values()));
  };

  useEffect(() => {
    apiGet<{ manifest: ManifestItem[]; readiness: ReadinessReport }>("/api/integration/inventory")
      .then((d) => syncState(d.manifest, d.readiness))
      .catch(() => {});
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files ? Array.from(e.target.files) : [];
    e.target.value = "";
    if (files.length === 0) return;
    setLoading(true);
    try {
      const fd = new FormData();
      files.forEach((f) => {
        const relPath = (f as File & { webkitRelativePath?: string }).webkitRelativePath;
        fd.append("files", f, relPath && relPath.length > 0 ? relPath : f.name);
      });
      const res = await apiUpload<{
        added_count: number;
        skipped_count?: number;
        manifest: ManifestItem[];
        readiness: ReadinessReport;
      }>("/api/integration/upload", fd);
      syncState(res.manifest, res.readiness);
      showToast(
        res.skipped_count
          ? `Uploaded ${res.added_count} image(s) (skipped ${res.skipped_count} non-image file(s))`
          : `Uploaded ${res.added_count} image(s)`,
        "success"
      );
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadSample = async () => {
    setLoading(true);
    try {
      const res = await apiPost<{ added_count: number; manifest: ManifestItem[]; readiness: ReadinessReport }>(
        "/api/integration/load-sample"
      );
      syncState(res.manifest, res.readiness);
      showToast("Loaded 7 synthetic medical test images (includes 1 near-duplicate)", "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleStandardise = async () => {
    setLoading(true);
    try {
      const res = await apiPost<{ standardised_count: number; manifest: ManifestItem[]; readiness: ReadinessReport }>(
        "/api/integration/standardise",
        {
          target_width: targetW,
          target_height: targetH,
          target_format: targetFmt,
          convert_to_rgb: convertRgb,
        }
      );
      syncState(res.manifest, res.readiness);
      showToast(`Standardised ${res.standardised_count} image(s) to ${targetW}x${targetH}`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveLabels = async () => {
    setLoading(true);
    try {
      const res = await apiPost<{ updated_count: number; manifest: ManifestItem[]; readiness: ReadinessReport }>(
        "/api/integration/labels",
        { mappings: labelRows }
      );
      syncState(res.manifest, res.readiness);
      showToast(`Updated labels on ${res.updated_count} image(s)`, "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleSplit = async () => {
    setLoading(true);
    try {
      const res = await apiPost<{ readiness: ReadinessReport }>("/api/integration/split", {
        train_ratio: trainRatio,
        val_ratio: valRatio,
        test_ratio: testRatio,
        seed: 42,
      });
      setReadiness(res.readiness);
      showToast("Leakage-free train/val/test split generated", "success");
    } catch (err) {
      showToast((err as Error).message, "error");
    } finally {
      setLoading(false);
    }
  };

  const handleClear = async () => {
    await apiDelete("/api/integration/clear");
    setManifest([]);
    setReadiness(null);
    setLabelRows([]);
    showToast("Cleared image inventory", "info");
  };

  const classChartData = readiness
    ? Object.entries(readiness.class_distribution).map(([name, count]) => ({ name, count }))
    : [];

  return (
    <AppShell
      title="Module 3: Medical Data Integration & AI/ML Readiness"
      subtitle="Upload images or ZIP archives, detect exact/near duplicates, standardise dimensions, manage labels, and create leakage-free splits."
    >
      {/* Upload & Sample Bar */}
      <div className="glass-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="btn-primary cursor-pointer">
            <Upload className="w-4 h-4" />
            <span>Upload Images / ZIP</span>
            <input type="file" multiple accept=".jpg,.jpeg,.png,.bmp,.zip" onChange={handleUpload} className="hidden" />
          </label>
          <label className="btn-secondary cursor-pointer">
            <FolderUp className="w-4 h-4 text-blue-400" />
            <span>Upload Folder</span>
            <input
              type="file"
              multiple
              onChange={handleUpload}
              className="hidden"
              {...({ webkitdirectory: "", directory: "" } as React.InputHTMLAttributes<HTMLInputElement>)}
            />
          </label>
          <button onClick={handleLoadSample} disabled={loading} className="btn-secondary">
            <Database className="w-4 h-4 text-emerald-400" />
            <span>Load 7 Synthetic Images</span>
          </button>
          {manifest.length > 0 && (
            <button onClick={handleClear} className="btn-secondary text-rose-300 hover:text-rose-200">
              <Trash2 className="w-4 h-4" />
              <span>Clear</span>
            </button>
          )}
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="text-slate-400">Max 250 MB/file · Subfolder names auto-label classes</span>
          {readiness && (
            <span className="px-3 py-1.5 rounded-xl bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold">
              AI Readiness Score: {readiness.readiness_score}%
            </span>
          )}
        </div>
      </div>

      {manifest.length === 0 ? (
        <div className="glass-card p-12 text-center space-y-3">
          <Images className="w-12 h-12 text-emerald-400 mx-auto opacity-80" />
          <h2 className="text-lg font-semibold text-white">No Medical Images Loaded</h2>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            Upload JPG, JPEG, PNG, BMP images or a ZIP archive, or load the 7 synthetic demonstration images to inspect quality, duplicates, and AI readiness.
          </p>
        </div>
      ) : (
        <>
          {/* Controls Row: Standardisation + Splitting */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Standardisation */}
            <div className="glass-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-white flex items-center gap-2">
                  <Sliders className="w-4 h-4 text-emerald-400" />
                  Image Standardisation
                </h2>
                <button onClick={handleStandardise} disabled={loading} className="btn-primary">
                  Standardise All
                </button>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Width (px)</label>
                  <input type="number" value={targetW} onChange={(e) => setTargetW(Number(e.target.value))} className="input-field" />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Height (px)</label>
                  <input type="number" value={targetH} onChange={(e) => setTargetH(Number(e.target.value))} className="input-field" />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Format</label>
                  <select
                    value={targetFmt}
                    onChange={(e) => setTargetFmt(e.target.value as "PNG" | "JPEG")}
                    className="input-field"
                  >
                    <option value="PNG">PNG</option>
                    <option value="JPEG">JPEG</option>
                  </select>
                </div>
                <div className="flex items-end pb-2">
                  <label className="flex items-center gap-2 text-xs text-slate-200 cursor-pointer">
                    <input type="checkbox" checked={convertRgb} onChange={(e) => setConvertRgb(e.target.checked)} />
                    <span>Force RGB</span>
                  </label>
                </div>
              </div>
            </div>

            {/* Leakage-Free Split */}
            <div className="glass-card p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-white flex items-center gap-2">
                  <GitBranch className="w-4 h-4 text-blue-400" />
                  Leakage-Free Dataset Split
                </h2>
                <button onClick={handleSplit} disabled={loading} className="btn-primary">
                  Generate Split
                </button>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Train Ratio</label>
                  <input type="number" step="0.05" value={trainRatio} onChange={(e) => setTrainRatio(Number(e.target.value))} className="input-field" />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Val Ratio</label>
                  <input type="number" step="0.05" value={valRatio} onChange={(e) => setValRatio(Number(e.target.value))} className="input-field" />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Test Ratio</label>
                  <input type="number" step="0.05" value={testRatio} onChange={(e) => setTestRatio(Number(e.target.value))} className="input-field" />
                </div>
              </div>
              {readiness?.split_summary && (
                <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 text-xs flex flex-wrap items-center justify-between gap-2">
                  <span className="text-slate-200">
                    Train: <strong>{readiness.split_summary.train_count}</strong> · Val:{" "}
                    <strong>{readiness.split_summary.val_count}</strong> · Test:{" "}
                    <strong>{readiness.split_summary.test_count}</strong>
                  </span>
                  <span className={readiness.split_summary.leakage_detected ? "text-rose-400" : "text-emerald-400"}>
                    {readiness.split_summary.leakage_details}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Readiness Checklist & Class Distribution */}
          {readiness && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="glass-card p-5 space-y-3">
                <h3 className="text-base font-semibold text-white">AI Readiness Checklist</h3>
                <div className="space-y-2">
                  {readiness.checklist.map((item) => (
                    <div
                      key={item.name}
                      className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-start justify-between gap-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-white">{item.name}</p>
                        <p className="text-slate-400 mt-0.5">{item.detail}</p>
                      </div>
                      {item.passed ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                      ) : (
                        <XCircle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="glass-card p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-semibold text-white">Class Distribution</h3>
                  {readiness.class_imbalance_ratio !== null && (
                    <span className="text-xs text-slate-400">
                      Imbalance Ratio: {readiness.class_imbalance_ratio}:1
                    </span>
                  )}
                </div>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={classChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                      <Bar dataKey="count" name="Images" fill="#10b981" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {/* Label Management */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-white flex items-center gap-2">
                  <Tags className="w-4 h-4 text-emerald-400" />
                  Label Management & Optional Terminology Codes
                </h3>
                <p className="text-xs text-slate-400">
                  Rename or group subclasses, and optionally enter verified SNOMED CT or ICD-O codes.
                </p>
              </div>
              <div className="flex gap-2">
                <button onClick={handleSaveLabels} disabled={loading} className="btn-primary">
                  Save Label Mappings
                </button>
                <a href={`${API_BASE}/api/integration/labels/export`} className="btn-secondary">
                  <Download className="w-4 h-4" />
                  <span>Export JSON</span>
                </a>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {labelRows.map((row, idx) => (
                <div key={row.original_label} className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <label className="block text-[10px] text-slate-500 mb-1">Class Name</label>
                    <input
                      type="text"
                      value={row.new_label}
                      onChange={(e) => {
                        const val = e.target.value;
                        setLabelRows((prev) => prev.map((r, i) => (i === idx ? { ...r, new_label: val } : r)));
                      }}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-slate-500 mb-1">SNOMED CT (optional)</label>
                    <input
                      type="text"
                      value={row.snomed_code}
                      placeholder="e.g. optional"
                      onChange={(e) => {
                        const val = e.target.value;
                        setLabelRows((prev) => prev.map((r, i) => (i === idx ? { ...r, snomed_code: val } : r)));
                      }}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-slate-500 mb-1">ICD-O (optional)</label>
                    <input
                      type="text"
                      value={row.icd_o_code}
                      placeholder="e.g. optional"
                      onChange={(e) => {
                        const val = e.target.value;
                        setLabelRows((prev) => prev.map((r, i) => (i === idx ? { ...r, icd_o_code: val } : r)));
                      }}
                      className="input-field py-1.5 text-xs"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Image Inventory Manifest */}
          <div className="glass-card p-5 space-y-3">
            <h3 className="text-base font-semibold text-white">Image Inventory Manifest ({manifest.length})</h3>
            <div className="overflow-x-auto max-h-80 rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-900/90 text-slate-300 sticky top-0">
                  <tr>
                    <th className="px-3 py-2.5">Preview</th>
                    <th className="px-3 py-2.5">Filename</th>
                    <th className="px-3 py-2.5">Class Label</th>
                    <th className="px-3 py-2.5">Dimensions</th>
                    <th className="px-3 py-2.5">Format / Mode</th>
                    <th className="px-3 py-2.5">Size</th>
                    <th className="px-3 py-2.5">Quality / Duplicate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {manifest.map((img) => (
                    <tr key={img.image_id} className="hover:bg-slate-800/30">
                      <td className="px-3 py-2">
                        {img.preview_url && !img.is_corrupted ? (
                          <img
                            src={`${API_BASE}${img.preview_url}`}
                            alt={img.filename}
                            className="w-10 h-10 rounded-lg object-cover border border-slate-700"
                          />
                        ) : (
                          <span className="text-rose-400">Err</span>
                        )}
                      </td>
                      <td className="px-3 py-2 font-medium text-slate-200">{img.filename}</td>
                      <td className="px-3 py-2 text-emerald-300">{img.label}</td>
                      <td className="px-3 py-2 text-slate-300">{img.width}&times;{img.height}</td>
                      <td className="px-3 py-2 text-slate-300">{img.format} / {img.color_mode}</td>
                      <td className="px-3 py-2 text-slate-400">{(img.file_size_bytes / 1024).toFixed(1)} KB</td>
                      <td className="px-3 py-2">
                        {img.is_corrupted ? (
                          <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300">Corrupted</span>
                        ) : img.duplicate_group_id ? (
                          <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">
                            {img.duplicate_group_id}
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300">Valid</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </AppShell>
  );
}
