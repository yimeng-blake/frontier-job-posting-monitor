import { AlertFeed } from "@/components/AlertFeed";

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

export default async function AlertsPage() {
  const alerts = await safeFetch(`${API}/api/alerts?limit=100`, [] as any[]);

  const critical = alerts.filter((a: any) => a.severity === "critical");
  const warning = alerts.filter((a: any) => a.severity === "warning");
  const info = alerts.filter((a: any) => a.severity === "info");

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-3xl font-bold text-white">Alerts</h1>
          <p className="text-slate-400 mt-1">Tier-aware disruption signals</p>
        </div>
        <div className="flex gap-3 text-sm">
          <span className="text-red-400">{critical.length} critical</span>
          <span className="text-amber-400">{warning.length} warning</span>
          <span className="text-slate-400">{info.length} info</span>
        </div>
      </div>

      {alerts.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-10 text-center">
          <p className="text-slate-400 text-lg">No alerts yet</p>
          <p className="text-slate-600 text-sm mt-2">
            Alerts are generated when the daily pipeline detects meaningful changes:
          </p>
          <div className="mt-4 text-left max-w-md mx-auto space-y-2 text-sm">
            <div className="flex gap-2">
              <span className="text-red-400 font-semibold w-20">CRITICAL</span>
              <span className="text-slate-500">Lab enters a new vertical, or vertical AI company expands cross-vertical</span>
            </div>
            <div className="flex gap-2">
              <span className="text-amber-400 font-semibold w-20">WARNING</span>
              <span className="text-slate-500">Domain expert surge (5+ roles), velocity spike (30%+ MoM), convergence signal</span>
            </div>
            <div className="flex gap-2">
              <span className="text-slate-400 font-semibold w-20">INFO</span>
              <span className="text-slate-500">Major growth/shrink in total posting count (20%+)</span>
            </div>
          </div>
          <p className="text-slate-600 text-xs mt-6">
            Run the pipeline a second time to generate the first day-over-day diff.
          </p>
        </div>
      ) : (
        <AlertFeed alerts={alerts} />
      )}
    </div>
  );
}
