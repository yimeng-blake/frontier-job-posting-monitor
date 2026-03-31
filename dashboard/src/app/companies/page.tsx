import { CompanyTable } from "@/components/CompanyTable";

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

export default async function CompaniesPage() {
  const companies = await safeFetch(`${API}/api/companies`, [] as any[]);

  const tier1 = companies.filter((c: any) => c.tier === 1);
  const tier2 = companies.filter((c: any) => c.tier === 2);
  const tier3 = companies.filter((c: any) => c.tier === 3);

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-white">Monitored Companies</h1>
        <p className="text-slate-400 mt-1">{companies.length} AI companies across 3 tiers</p>
      </div>

      <div>
        <h2 className="text-lg font-semibold text-cyan-400 mb-3">Tier 1 — Foundation Labs</h2>
        <p className="text-xs text-slate-500 mb-3">New vertical entry = strongest disruption signal</p>
        <CompanyTable companies={tier1} />
      </div>

      <div>
        <h2 className="text-lg font-semibold text-emerald-400 mb-3">Tier 2 — Vertical AI</h2>
        <p className="text-xs text-slate-500 mb-3">Growth rate = disruption velocity. Cross-vertical expansion = critical alert.</p>
        <CompanyTable companies={tier2} />
      </div>

      <div>
        <h2 className="text-lg font-semibold text-blue-400 mb-3">Tier 3 — AI Infrastructure</h2>
        <p className="text-xs text-slate-500 mb-3">Convergence signals only — meaningful when 3+ companies signal same vertical</p>
        <CompanyTable companies={tier3} />
      </div>
    </div>
  );
}
