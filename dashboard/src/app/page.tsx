import { TierCards } from "@/components/TierCards";
import { CompanyTable } from "@/components/CompanyTable";
import { VerticalGrid } from "@/components/VerticalGrid";
import { AlertFeed } from "@/components/AlertFeed";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchData(path: string, fallback: any = null) {
  try {
    const res = await fetch(`${API}${path}`, { cache: "no-store" });
    if (!res.ok) return fallback;
    const text = await res.text();
    return JSON.parse(text);
  } catch {
    return fallback;
  }
}

export default async function Home() {
  const [overview, companies, verticals, latestBrief] = await Promise.all([
    fetchData("/api/dashboard/overview", { tiers: [], signal_scores: [], recent_alerts: [] }),
    fetchData("/api/companies", []),
    fetchData("/api/verticals", []),
    fetchData("/api/briefs/latest", null),
  ]);

  const totalPostings = (overview.tiers || []).reduce((s: number, t: any) => s + (t.postings || 0), 0);
  const hasBrief = latestBrief && !latestBrief.error;

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      {/* Header stats */}
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-white">Dashboard</h1>
          <p className="text-slate-400 mt-1">
            AI hiring signals mapped to software disruption
          </p>
        </div>
        <div className="text-right">
          <p className="text-3xl font-bold text-cyan-400">{totalPostings.toLocaleString()}</p>
          <p className="text-xs text-slate-500">active postings tracked</p>
        </div>
      </div>

      {/* Latest daily brief — the lead story */}
      {hasBrief && (
        <a href="/briefs" className="block rounded-lg border border-cyan-400/30 bg-cyan-400/5 p-6 hover:border-cyan-400/50 transition-colors">
          <div className="flex items-center gap-3 mb-3">
            <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-cyan-400/20 text-cyan-400">
              DAILY BRIEF
            </span>
            <time className="text-xs font-mono text-slate-500">{latestBrief.date}</time>
          </div>
          <h2 className="text-lg font-bold text-cyan-400 mb-2">{latestBrief.headline}</h2>
          <p className="text-sm text-slate-300 line-clamp-3">
            {latestBrief.body.split("\n\n")[0]}
          </p>
          <p className="text-xs text-cyan-400/60 mt-3">Read full brief &rarr;</p>
        </a>
      )}

      {/* Tier summary cards */}
      <TierCards tiers={overview.tiers} />

      {/* Signal scores + alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <VerticalGrid verticals={verticals} />
        </div>
        <div>
          <AlertFeed alerts={overview.recent_alerts} />
        </div>
      </div>

      {/* Company table */}
      <CompanyTable companies={companies} />
    </div>
  );
}
