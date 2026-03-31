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

interface Vertical {
  id: number;
  name: string;
  slug: string;
  classified_postings: number;
  ticker_count: number;
}

export default async function VerticalsPage() {
  const verticals: Vertical[] = await safeFetch(`${API}/api/verticals`, [] as Vertical[]);

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-white">Industry Verticals</h1>
        <p className="text-slate-400 mt-1">13 verticals mapped to at-risk public companies</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {verticals.map((v) => (
          <a
            key={v.slug}
            href={`/verticals/${v.slug}`}
            className="rounded-lg border border-slate-800 bg-slate-900 p-5 hover:border-cyan-400/40 transition-colors group"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="font-semibold text-white group-hover:text-cyan-400 transition-colors">{v.name}</span>
            </div>
            <div className="flex items-end justify-between">
              <div>
                <span className="text-3xl font-bold text-cyan-400">{v.classified_postings}</span>
                <span className="text-xs text-slate-500 ml-2">classified postings</span>
              </div>
              <div className="text-right">
                <span className="text-lg font-semibold text-slate-400">{v.ticker_count}</span>
                <span className="text-xs text-slate-500 ml-1">tickers</span>
              </div>
            </div>
          </a>
        ))}
      </div>
    </div>
  );
}
