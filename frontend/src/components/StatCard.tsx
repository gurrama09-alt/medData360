import React from "react";
import { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: LucideIcon;
  accent?: "emerald" | "blue" | "cyan" | "amber";
}

export function StatCard({ label, value, sublabel, icon: Icon, accent = "emerald" }: StatCardProps) {
  const colorMap = {
    emerald: "text-emerald-400 bg-emerald-500/15 border-emerald-500/30",
    blue: "text-blue-400 bg-blue-500/15 border-blue-500/30",
    cyan: "text-cyan-400 bg-cyan-500/15 border-cyan-500/30",
    amber: "text-amber-400 bg-amber-500/15 border-amber-500/30",
  }[accent];

  return (
    <div className="glass-card-hover p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
          <p className="text-2xl font-bold text-white mt-1.5">{value}</p>
          {sublabel && <p className="text-xs text-slate-400 mt-1">{sublabel}</p>}
        </div>
        <div className={`p-2.5 rounded-xl border ${colorMap}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}
