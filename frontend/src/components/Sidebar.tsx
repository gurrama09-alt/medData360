"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  FileBarChart2,
  FileText,
  Images,
  LayoutDashboard,
  LogOut,
  ShieldCheck,
  X,
} from "lucide-react";
import { Logo } from "./Logo";
import { useAuth } from "@/lib/auth";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/privacy", label: "Privacy & Anonymisation", icon: ShieldCheck },
  { href: "/interpretation", label: "Clinical Interpretation", icon: FileText },
  { href: "/integration", label: "Image Integration & AI", icon: Images },
  { href: "/reports", label: "Unified Reports", icon: FileBarChart2 },
];

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pathname = usePathname();
  const { user, isDemoMode, logout } = useAuth();

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/70 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-72 bg-slate-950/85 backdrop-blur-xl border-r border-slate-800/80 flex flex-col transition-transform duration-200 ${
          open ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="p-5 border-b border-slate-800/70 flex items-center justify-between">
          <Logo />
          <button onClick={onClose} className="lg:hidden text-slate-400 hover:text-white" aria-label="Close menu">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-4 space-y-1.5 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? "bg-gradient-to-r from-emerald-500/20 to-blue-500/15 text-emerald-300 border border-emerald-500/30 shadow-inner"
                    : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? "text-emerald-400" : "text-slate-400"}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800/70 space-y-3">
          <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-xs">
            <div className="flex items-center justify-between mb-1">
              <span className="text-slate-400">Auth Mode</span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                  isDemoMode
                    ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                    : "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                }`}
              >
                {isDemoMode ? "Local Demo Mode" : "Supabase Auth"}
              </span>
            </div>
            <p className="text-slate-200 font-medium truncate">{user?.name}</p>
            <p className="text-slate-400 truncate text-[11px]">{user?.email}</p>
          </div>

          <button
            onClick={() => logout()}
            className="w-full btn-secondary justify-start text-rose-300 hover:text-rose-200 hover:border-rose-500/40"
          >
            <LogOut className="w-4 h-4" />
            <span>Sign Out</span>
          </button>

          <div className="flex items-center gap-2 text-[11px] text-slate-500 px-1">
            <Activity className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
            <span>Demo platform · Not for clinical use</span>
          </div>
        </div>
      </aside>
    </>
  );
}
