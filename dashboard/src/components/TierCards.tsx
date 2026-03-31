"use client";

const TIER_META: Record<number, { label: string; desc: string; color: string; bg: string }> = {
  1: { label: "Foundation Labs", desc: "New capability detection", color: "text-cyan-400", bg: "bg-cyan-400/10 border-cyan-400/20" },
  2: { label: "Vertical AI", desc: "Disruption velocity", color: "text-emerald-400", bg: "bg-emerald-400/10 border-emerald-400/20" },
  3: { label: "AI Infrastructure", desc: "Convergence signals", color: "text-blue-400", bg: "bg-blue-400/10 border-blue-400/20" },
};

export function TierCards({ tiers }: { tiers: { tier: number; companies: number; postings: number }[] }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      {tiers.map((t) => {
        const meta = TIER_META[t.tier] || TIER_META[1];
        return (
          <div key={t.tier} className={`rounded-lg border p-5 ${meta.bg}`}>
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-semibold tracking-widest text-slate-500">TIER {t.tier}</span>
              <span className={`text-xs font-medium ${meta.color}`}>{meta.label}</span>
            </div>
            <p className={`text-3xl font-bold ${meta.color}`}>{t.postings.toLocaleString()}</p>
            <p className="text-sm text-slate-500 mt-1">{t.companies} companies</p>
            <p className="text-xs text-slate-600 mt-2">{meta.desc}</p>
          </div>
        );
      })}
    </div>
  );
}
