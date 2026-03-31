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

interface Brief {
  date: string;
  headline: string;
  body: string;
  changes_summary: string;
  vertical_movements: string;
}

export default async function BriefsPage() {
  const briefs: Brief[] = await safeFetch(`${API}/api/briefs?limit=30`, [] as Brief[]);

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-white">Daily Intelligence Briefs</h1>
        <p className="text-slate-400 mt-1">
          What changed, what it means, and how it connects to prior patterns
        </p>
      </div>

      {briefs.length === 0 ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-10 text-center">
          <p className="text-slate-400 text-lg">No briefs yet</p>
          <p className="text-slate-600 text-sm mt-2">
            The first brief generates after the second daily pipeline run,
            when there are day-over-day changes to analyze.
          </p>
          <p className="text-slate-600 text-sm mt-1">
            Each subsequent brief references the prior one for continuity,
            building a running narrative of how the hiring landscape is shifting.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {briefs.map((b, i) => (
            <article
              key={b.date}
              className={`rounded-lg border p-6 ${
                i === 0
                  ? "border-cyan-400/30 bg-cyan-400/5"
                  : "border-slate-800 bg-slate-900"
              }`}
            >
              <div className="flex items-center gap-3 mb-4">
                <time className="text-xs font-mono text-slate-500">{b.date}</time>
                {i === 0 && (
                  <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-cyan-400/20 text-cyan-400">
                    LATEST
                  </span>
                )}
              </div>

              <h2 className={`text-xl font-bold mb-4 ${i === 0 ? "text-cyan-400" : "text-white"}`}>
                {b.headline}
              </h2>

              <Prose>{b.body}</Prose>

              {(b.changes_summary || b.vertical_movements) && (
                <div className="mt-4 pt-4 border-t border-slate-700/50 grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {b.changes_summary && (
                    <div>
                      <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">
                        Changes
                      </h3>
                      <p className="text-xs text-slate-400">{b.changes_summary}</p>
                    </div>
                  )}
                  {b.vertical_movements && (
                    <div>
                      <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">
                        Vertical Movements
                      </h3>
                      <p className="text-xs text-slate-400">{b.vertical_movements}</p>
                    </div>
                  )}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
