"use client";

interface Alert {
  type: string;
  severity: string;
  title: string;
  body: string;
  tickers: string[] | null;
  created_at: string;
}

const SEVERITY_STYLES: Record<string, string> = {
  critical: "border-red-500/40 bg-red-500/5",
  warning: "border-amber-500/40 bg-amber-500/5",
  info: "border-slate-700 bg-slate-900",
};

const SEVERITY_BADGE: Record<string, string> = {
  critical: "bg-red-500 text-white",
  warning: "bg-amber-500 text-black",
  info: "bg-slate-700 text-slate-300",
};

export function AlertFeed({ alerts }: { alerts: Alert[] }) {
  return (
    <div>
      <h2 className="text-lg font-semibold text-white mb-4">Recent Alerts</h2>
      {alerts.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-6 text-center">
          <p className="text-slate-500 text-sm">No alerts yet.</p>
          <p className="text-slate-600 text-xs mt-1">Alerts appear after the first day-over-day diff.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((a, i) => (
            <div key={i} className={`rounded-lg border p-4 ${SEVERITY_STYLES[a.severity] || SEVERITY_STYLES.info}`}>
              <div className="flex items-center gap-2 mb-1">
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${SEVERITY_BADGE[a.severity]}`}>
                  {a.severity.toUpperCase()}
                </span>
                <span className="text-xs text-slate-500">{a.type}</span>
              </div>
              <p className="text-sm font-medium text-white">{a.title}</p>
              <p className="text-xs text-slate-400 mt-1">{a.body}</p>
              {a.tickers && a.tickers.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {(typeof a.tickers === "string" ? JSON.parse(a.tickers) : a.tickers).map((t: string) => (
                    <span key={t} className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-cyan-400 font-mono">
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
