import React from "react";

export function Logo({ size = 36, showText = true }: { size?: number; showText?: boolean }) {
  return (
    <div className="flex items-center gap-3 select-none">
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0 drop-shadow-[0_0_10px_rgba(16,185,129,0.35)]"
      >
        <defs>
          <linearGradient id="medShieldGrad" x1="6" y1="4" x2="42" y2="44" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#1e40af" />
            <stop offset="55%" stopColor="#0f766e" />
            <stop offset="100%" stopColor="#10b981" />
          </linearGradient>
        </defs>
        {/* Shield */}
        <path
          d="M24 3L6 10.5V22.5C6 33.8 13.7 42.6 24 45.5C34.3 42.6 42 33.8 42 22.5V10.5L24 3Z"
          fill="url(#medShieldGrad)"
          fillOpacity="0.22"
          stroke="url(#medShieldGrad)"
          strokeWidth="2.4"
        />
        {/* Medical Cross */}
        <rect x="21" y="13" width="6" height="18" rx="1.5" fill="#34d399" />
        <rect x="15" y="19" width="18" height="6" rx="1.5" fill="#34d399" />
        {/* AI / Data Nodes */}
        <circle cx="14" cy="14" r="2.2" fill="#60a5fa" />
        <circle cx="34" cy="14" r="2.2" fill="#60a5fa" />
        <circle cx="24" cy="36.5" r="2.2" fill="#a7f3d0" />
        <path d="M15.8 15.2L21 19.5M32.2 15.2L27 19.5M24 31V34.3" stroke="#93c5fd" strokeWidth="1.4" strokeLinecap="round" />
      </svg>
      {showText && (
        <div className="leading-tight">
          <span className="text-lg font-bold tracking-tight text-white">
            MedData<span className="text-emerald-400">360</span>
          </span>
          <p className="text-[10px] uppercase tracking-widest text-slate-400 font-medium">
            Medical Intelligence
          </p>
        </div>
      )}
    </div>
  );
}
