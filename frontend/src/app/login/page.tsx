"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Lock, Mail, Sparkles } from "lucide-react";
import { Logo } from "@/components/Logo";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/Toast";

export default function LoginPage() {
  const { login, loginDemo, isDemoMode } = useAuth();
  const { showToast } = useToast();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    const { error } = await login(email, password);
    setSubmitting(false);
    if (error) {
      showToast(error, "error");
      return;
    }
    showToast("Signed in to MedData360", "success");
    router.replace("/");
  };

  const handleDemo = () => {
    loginDemo();
    showToast("Signed in with Local Demo Mode", "info");
    router.replace("/");
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md glass-card p-8 space-y-6">
        <div className="flex flex-col items-center text-center space-y-2">
          <Logo size={44} />
          <h1 className="text-xl font-bold text-white pt-2">Sign in to MedData360</h1>
          <p className="text-xs text-slate-400">
            Unified Medical Data Privacy, Clinical Interpretation & AI Readiness
          </p>
          {isDemoMode && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30">
              <Sparkles className="w-3.5 h-3.5" />
              Local Demo Mode Active (Supabase not configured)
            </span>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="clinician@hospital.org"
                className="input-field pl-10"
              />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs font-medium text-slate-300">Password</label>
              <Link href="/forgot-password" className="text-xs text-emerald-400 hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-500 absolute left-3.5 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="input-field pl-10"
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="w-full btn-primary">
            <span>{submitting ? "Signing in..." : "Sign In"}</span>
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>

        {isDemoMode && (
          <div className="pt-2 border-t border-slate-800 space-y-2">
            <button type="button" onClick={handleDemo} className="w-full btn-secondary">
              <Sparkles className="w-4 h-4 text-emerald-400" />
              <span>One-Click Local Demo Access</span>
            </button>
          </div>
        )}

        <p className="text-center text-xs text-slate-400">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="text-emerald-400 font-medium hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
