"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Brain,
  CopyCheck,
  Database,
  FileBarChart2,
  FileText,
  Images,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatCard } from "@/components/StatCard";
import { apiGet } from "@/lib/api";

interface ActivityItem {
  id: string;
  module: string;
  action: string;
  detail: string;
  timestamp: string;
  duration_ms: number;
}

interface DashboardStats {
  total_datasets_processed: number;
  total_records_analysed: number;
  privacy_risk_reduction_pct: number;
  medical_entities_extracted: number;
  images_processed: number;
  duplicate_images_detected: number;
  ai_readiness_score: number;
  recent_activities: ActivityItem[];
  disclaimer: string;
}

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  const loadStats = () => {
    setLoading(true);
    apiGet<DashboardStats>("/api/dashboard/stats")
      .then((d) => setStats(d))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStats();
  }, []);

  return (
    <AppShell
      title="MedData360 Intelligence Dashboard"
      subtitle="Live operational metrics across Privacy, Clinical Interpretation, and AI/ML Readiness"
    >
      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-400">
          All metrics update dynamically from actual backend processing operations.
        </p>
        <button onClick={loadStats} className="btn-secondary py-1.5 px-3 text-xs">
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Dynamic Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Datasets Processed"
          value={stats?.total_datasets_processed ?? 0}
          sublabel={`${stats?.total_records_analysed ?? 0} records analysed`}
          icon={Database}
          accent="blue"
        />
        <StatCard
          label="Privacy Risk Reduction"
          value={`${stats?.privacy_risk_reduction_pct ?? 0}%`}
          sublabel="After k-anonymity & suppression"
          icon={ShieldCheck}
          accent="emerald"
        />
        <StatCard
          label="Medical Entities Extracted"
          value={stats?.medical_entities_extracted ?? 0}
          sublabel="With assertion & severity tags"
          icon={Brain}
          accent="cyan"
        />
        <StatCard
          label="AI Readiness Score"
          value={`${stats?.ai_readiness_score ?? 0}%`}
          sublabel={`${stats?.images_processed ?? 0} images · ${stats?.duplicate_images_detected ?? 0} duplicates`}
          icon={Sparkles}
          accent="amber"
        />
      </div>

      {/* Secondary Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          label="Total Records Analysed"
          value={stats?.total_records_analysed ?? 0}
          icon={FileText}
          accent="blue"
        />
        <StatCard
          label="Images Processed"
          value={stats?.images_processed ?? 0}
          icon={Images}
          accent="emerald"
        />
        <StatCard
          label="Duplicate Images Detected"
          value={stats?.duplicate_images_detected ?? 0}
          icon={CopyCheck}
          accent="amber"
        />
      </div>

      {/* Three Prominent Module Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Link href="/privacy" className="glass-card-hover p-6 flex flex-col justify-between space-y-4 group">
          <div className="space-y-3">
            <div className="w-11 h-11 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6 text-emerald-400" />
            </div>
            <h2 className="text-lg font-bold text-white">1. Privacy & Anonymisation</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Upload CSV, JSON, or FHIR records, classify identifiers, assess re-identification risk, and verify k-anonymity, l-diversity, and t-closeness.
            </p>
          </div>
          <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-400 group-hover:translate-x-1 transition-transform">
            <span>Open Privacy Workspace</span>
            <ArrowRight className="w-4 h-4" />
          </div>
        </Link>

        <Link href="/interpretation" className="glass-card-hover p-6 flex flex-col justify-between space-y-4 group">
          <div className="space-y-3">
            <div className="w-11 h-11 rounded-xl bg-blue-500/15 border border-blue-500/30 flex items-center justify-center">
              <FileText className="w-6 h-6 text-blue-400" />
            </div>
            <h2 className="text-lg font-bold text-white">2. Clinical Interpretation</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Extract diseases, symptoms, medicines, and assertions (Present/Absent/Possible), populate structured forms, search similar cases, and analyse images.
            </p>
          </div>
          <div className="flex items-center gap-1.5 text-xs font-semibold text-blue-400 group-hover:translate-x-1 transition-transform">
            <span>Open Clinical Workspace</span>
            <ArrowRight className="w-4 h-4" />
          </div>
        </Link>

        <Link href="/integration" className="glass-card-hover p-6 flex flex-col justify-between space-y-4 group">
          <div className="space-y-3">
            <div className="w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center">
              <Images className="w-6 h-6 text-cyan-400" />
            </div>
            <h2 className="text-lg font-bold text-white">3. Image Integration & AI Readiness</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Ingest images or ZIPs, detect exact and perceptual-hash duplicates, standardise to 224&times;224 RGB, manage labels, and create leakage-free splits.
            </p>
          </div>
          <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-400 group-hover:translate-x-1 transition-transform">
            <span>Open Integration Workspace</span>
            <ArrowRight className="w-4 h-4" />
          </div>
        </Link>
      </div>

      {/* Recent Activities */}
      <div className="glass-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Activity className="w-4 h-4 text-emerald-400" />
            Recent Platform Activities
          </h2>
          <Link href="/reports" className="text-xs text-emerald-400 hover:underline flex items-center gap-1">
            <FileBarChart2 className="w-3.5 h-3.5" />
            <span>View Unified Report</span>
          </Link>
        </div>

        {!stats || stats.recent_activities.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-400 border border-dashed border-slate-800 rounded-xl">
            No processing activities recorded yet. Open any module above and load sample data or upload your files.
          </div>
        ) : (
          <div className="divide-y divide-slate-800/60">
            {stats.recent_activities.map((act) => (
              <div key={act.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-3">
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-emerald-300 uppercase text-[10px] font-semibold">
                    {act.module}
                  </span>
                  <span className="font-semibold text-white">{act.action}</span>
                  <span className="text-slate-400">{act.detail}</span>
                </div>
                <span className="text-slate-500">
                  {act.duration_ms > 0 ? `${act.duration_ms} ms · ` : ""}
                  {new Date(act.timestamp).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
