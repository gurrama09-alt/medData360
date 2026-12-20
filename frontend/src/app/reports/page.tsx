"use client";

import React, { useEffect, useState } from "react";
import { Download, FileBarChart2, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { API_BASE, apiGet } from "@/lib/api";

interface UnifiedReport {
  generated_at: string;
  platform: string;
  disclaimer: string;
  dataset_information: {
    datasets_loaded: number;
    dataset_names: string[];
    images_in_inventory: number;
    clinical_analyses_run: number;
  };
  processing_statistics: Record<string, unknown>;
  privacy_analysis: Record<string, unknown> | null;
  clinical_extraction_results: Record<string, unknown> | null;
  image_quality_and_readiness: Record<string, unknown> | null;
  total_processing_duration_ms: number;
}

export default function ReportsPage() {
  const [report, setReport] = useState<UnifiedReport | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchReport = () => {
    setLoading(true);
    apiGet<UnifiedReport>("/api/reports/unified")
      .then((d) => setReport(d))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchReport();
  }, []);

  return (
    <AppShell
      title="Unified Intelligence Reports"
      subtitle="Consolidated report across Privacy, Clinical Interpretation, and Image AI Readiness with PDF & CSV exports."
    >
      <div className="glass-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <FileBarChart2 className="w-6 h-6 text-emerald-400" />
          <div>
            <h2 className="text-base font-semibold text-white">MedData360 Unified Report</h2>
            <p className="text-xs text-slate-400">
              {report ? `Generated at ${new Date(report.generated_at).toLocaleString()} · Total duration: ${report.total_processing_duration_ms} ms` : "Loading..."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <button onClick={fetchReport} className="btn-secondary">
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
          <a href={`${API_BASE}/api/reports/unified/csv`} className="btn-secondary">
            <Download className="w-4 h-4" />
            <span>Export CSV</span>
          </a>
          <a href={`${API_BASE}/api/reports/unified/pdf`} className="btn-primary">
            <Download className="w-4 h-4" />
            <span>Export PDF</span>
          </a>
        </div>
      </div>

      {report && (
        <div className="space-y-6">
          <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-200">
            {report.disclaimer}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="glass-card p-5 space-y-2 text-xs">
              <h3 className="text-sm font-semibold text-white">Dataset Information</h3>
              <p className="text-slate-300">Datasets Loaded: {report.dataset_information.datasets_loaded}</p>
              <p className="text-slate-400">
                Files: {report.dataset_information.dataset_names.join(", ") || "None"}
              </p>
              <p className="text-slate-300">Images in Inventory: {report.dataset_information.images_in_inventory}</p>
              <p className="text-slate-300">Clinical Analyses Run: {report.dataset_information.clinical_analyses_run}</p>
            </div>

            <div className="glass-card p-5 space-y-2 text-xs">
              <h3 className="text-sm font-semibold text-white">Processing Summary</h3>
              <p className="text-slate-300">
                Total Processing Duration: <strong className="text-emerald-400">{report.total_processing_duration_ms} ms</strong>
              </p>
              <p className="text-slate-300">
                Privacy Run Recorded: {report.privacy_analysis ? "Yes" : "Not yet"}
              </p>
              <p className="text-slate-300">
                Clinical Extraction Recorded: {report.clinical_extraction_results ? "Yes" : "Not yet"}
              </p>
              <p className="text-slate-300">
                AI Readiness Recorded: {report.image_quality_and_readiness ? "Yes" : "Not yet"}
              </p>
            </div>
          </div>

          <div className="glass-card p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">Full Report Payload (JSON)</h3>
            <pre className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-[11px] text-slate-300 overflow-x-auto max-h-96">
              {JSON.stringify(report, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </AppShell>
  );
}
