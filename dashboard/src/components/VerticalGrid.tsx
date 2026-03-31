"use client";

interface Vertical {
  slug: string;
  name: string;
  classified_postings: number;
  ticker_count: number;
}

export function VerticalGrid({ verticals }: { verticals: Vertical[] }) {
  return (
    <div>
      <h2 className="text-lg font-semibold text-white mb-4">Industry Verticals</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {verticals.map((v) => (
          <a
            key={v.slug}
            href={`/verticals/${v.slug}`}
            className="block rounded-lg border border-slate-800 bg-slate-900 p-4 hover:border-cyan-400/40 transition-colors"
          >
            <div className="flex items-center justify-between">
              <span className="font-medium text-white text-sm">{v.name}</span>
              <span className="text-xs text-slate-500">{v.ticker_count} tickers</span>
            </div>
            <div className="mt-2 flex items-end gap-2">
              <span className="text-2xl font-bold text-cyan-400">{v.classified_postings}</span>
              <span className="text-xs text-slate-500 mb-1">classified postings</span>
            </div>
          </a>
        ))}
      </div>
    </div>
  );
}
