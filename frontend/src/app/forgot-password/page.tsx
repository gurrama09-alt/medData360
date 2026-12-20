"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, Mail, Send } from "lucide-react";
import { Logo } from "@/components/Logo";
import { useAuth } from "@/lib/auth";
import { useToast } from "@/components/Toast";

export default function ForgotPasswordPage() {
  const { resetPassword } = useAuth();
  const { showToast } = useToast();
  const [email, setEmail] = useState("");
  const [info, setInfo] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    const { error, message } = await resetPassword(email);
    setSubmitting(false);
    if (error) {
      showToast(error, "error");
      return;
    }
    setInfo(message || "Check your inbox.");
    showToast("Password reset processed", "info");
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-md glass-card p-8 space-y-6">
        <div className="flex flex-col items-center text-center space-y-2">
          <Logo size={44} />
          <h1 className="text-xl font-bold text-white pt-2">Reset Password</h1>
          <p className="text-xs text-slate-400">
            Enter your email to receive reset instructions
          </p>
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

          <button type="submit" disabled={submitting} className="w-full btn-primary">
            <Send className="w-4 h-4" />
            <span>{submitting ? "Sending..." : "Send Reset Instructions"}</span>
          </button>
        </form>

        {info && (
          <div className="p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/30 text-xs text-blue-200 leading-relaxed">
            {info}
          </div>
        )}

        <Link
          href="/login"
          className="flex items-center justify-center gap-1.5 text-xs text-emerald-400 hover:underline"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to Sign In</span>
        </Link>
      </div>
    </div>
  );
}
