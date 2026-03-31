"use client";

interface Company {
  name: string;
  slug: string;
  tier: number;
  category: string;
  primary_vertical: string | null;
  active_postings: number;
  last_scraped: string;
}

const TIER_COLOR: Record<number, string> = {
  1: "text-cyan-400",
  2: "text-emerald-400",
  3: "text-blue-400",
};

export function CompanyTable({ companies }: { companies: Company[] }) {
  return (
    <div>
      <h2 className="text-lg font-semibold text-white mb-4">Monitored Companies</h2>
      <div className="rounded-lg border border-slate-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-900">
            <tr className="text-left text-xs text-slate-500 uppercase tracking-wider">
              <th className="px-4 py-3">Company</th>
              <th className="px-4 py-3">Tier</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Primary Vertical</th>
              <th className="px-4 py-3 text-right">Active Postings</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {companies.map((c) => (
              <tr key={c.slug} className="hover:bg-slate-900/50">
                <td className="px-4 py-3 font-medium text-white">{c.name}</td>
                <td className={`px-4 py-3 font-semibold ${TIER_COLOR[c.tier] || "text-slate-400"}`}>
                  T{c.tier}
                </td>
                <td className="px-4 py-3 text-slate-400 text-xs">
                  {c.category?.replace("_", " ")}
                </td>
                <td className="px-4 py-3 text-slate-400 text-xs">
                  {c.primary_vertical?.replace("_", " ") || "—"}
                </td>
                <td className="px-4 py-3 text-right font-mono text-cyan-400">
                  {c.active_postings}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
