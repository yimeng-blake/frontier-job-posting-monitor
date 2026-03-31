import { Prose } from "@/components/Prose";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function safeFetch<T>(url: string, fallback: T): Promise<T> {
  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) return fallback;
    return await res.json();
  } catch {
    return fallback;
  }
}

const RISK_BADGE: Record<string, string> = {
  high: "bg-red-500/20 text-red-400 border-red-500/30",
  medium: "bg-amber-500/20 text-amber-400 border-amber-500/30",
  low: "bg-green-500/20 text-green-400 border-green-500/30",
};

const TIER_COLOR: Record<number, string> = {
  1: "text-cyan-400",
  2: "text-emerald-400",
  3: "text-blue-400",
};

export default async function VerticalDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const vertical = await safeFetch(`${API}/api/verticals/${slug}`, { error: "unavailable" } as any);

  if (vertical.error) {
    return <div className="max-w-7xl mx-auto"><p className="text-red-400">Vertical not found.</p></div>;
  }

  const summary = vertical.summary;

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      <div>
        <a href="/verticals" className="text-xs text-slate-500 hover:text-cyan-400">&larr; All Verticals</a>
        <h1 className="text-3xl font-bold text-white mt-2">{vertical.name}</h1>
        <p className="text-slate-400 mt-1">{vertical.description}</p>
      </div>

      {/* Intelligence Brief */}
      {summary ? (
        <div className="rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-cyan-400">Intelligence Brief</h2>
            <span className="text-xs text-slate-500">Updated {summary.date}</span>
          </div>

          <div>
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Role Breakdown</h3>
            <Prose>{summary.role_breakdown}</Prose>
          </div>

          <div>
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Signal Analysis</h3>
            <Prose>{summary.signal_analysis}</Prose>
          </div>

          <div>
            <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Incumbent Impact</h3>
            <Prose>{summary.incumbent_impact}</Prose>
          </div>

          {summary.key_findings && summary.key_findings.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Key Findings</h3>
              <ul className="space-y-2">
                {(typeof summary.key_findings === "string"
                  ? JSON.parse(summary.key_findings)
                  : summary.key_findings
                ).map((f: string, i: number) => (
                  <li key={i} className="flex gap-2 text-sm">
                    <span className="text-cyan-400 font-bold shrink-0">{i + 1}.</span>
                    <span className="text-slate-300">{f}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-6 text-center">
          <p className="text-slate-500 text-sm">Intelligence brief not yet generated.</p>
          <p className="text-slate-600 text-xs mt-1">Run the summarizer after classification completes.</p>
        </div>
      )}

      {/* Signal Sources */}
      {vertical.posting_sources && vertical.posting_sources.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-white mb-4">Signal Sources</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {vertical.posting_sources.map((s: any) => (
              <div key={s.company_slug} className="rounded-lg border border-slate-800 bg-slate-900 p-4">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-white text-sm">{s.company_name}</span>
                  <span className={`text-xs font-semibold ${TIER_COLOR[s.tier] || "text-slate-400"}`}>T{s.tier}</span>
                </div>
                <p className="text-2xl font-bold text-cyan-400 mt-2">{s.posting_count}</p>
                <p className="text-xs text-slate-500">classified postings</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Classified Postings — what was actually matched */}
      {vertical.classified_postings && vertical.classified_postings.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-white mb-4">Classified Postings</h2>
          <p className="text-xs text-slate-500 mb-3">Job postings that triggered this vertical classification</p>
          <div className="rounded-lg border border-slate-800 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-900">
                <tr className="text-left text-xs text-slate-500 uppercase tracking-wider">
                  <th className="px-4 py-3">Company</th>
                  <th className="px-4 py-3">Tier</th>
                  <th className="px-4 py-3">Job Title</th>
                  <th className="px-4 py-3 text-right">Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {vertical.classified_postings.map((p: any, i: number) => (
                  <tr key={i} className="hover:bg-slate-900/50">
                    <td className="px-4 py-2.5 text-slate-300 text-xs">{p.company}</td>
                    <td className={`px-4 py-2.5 text-xs font-semibold ${TIER_COLOR[p.tier] || "text-slate-400"}`}>
                      T{p.tier}
                    </td>
                    <td className="px-4 py-2.5 text-white text-xs">{p.title}</td>
                    <td className="px-4 py-2.5 text-right text-xs font-mono text-cyan-400">
                      {(p.confidence * 100).toFixed(0)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* At-Risk Public Companies */}
      <div>
        <h2 className="text-lg font-semibold text-white mb-4">At-Risk Public Companies</h2>
        <div className="space-y-3">
          {vertical.companies.map((c: any) => (
            <div key={c.ticker} className="rounded-lg border border-slate-800 bg-slate-900 p-4">
              <div className="flex items-center gap-3 mb-2">
                <span className="font-mono text-cyan-400 font-bold text-lg">{c.ticker}</span>
                <span className="text-white font-medium">{c.company_name}</span>
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${RISK_BADGE[c.risk_level] || RISK_BADGE.medium}`}>
                  {c.risk_level.toUpperCase()}
                </span>
              </div>
              <p className="text-sm text-slate-400">{c.disruption_thesis}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
