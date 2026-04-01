import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Frontier Monitor",
  description: "AI hiring signals mapped to software disruption",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="bg-slate-950 text-slate-100 min-h-screen">
        <nav className="border-b border-slate-800 px-6 py-3 flex items-center gap-4">
          <span className="text-lg font-bold text-cyan-400 tracking-wide">FRONTIER MONITOR</span>
          <a href="/" className="text-sm text-slate-400 hover:text-white">Overview</a>
          <a href="/briefs" className="text-sm text-slate-400 hover:text-white">Daily Brief</a>
          <a href="/companies" className="text-sm text-slate-400 hover:text-white">Companies</a>
          <a href="/verticals" className="text-sm text-slate-400 hover:text-white">Verticals</a>
          <a href="/alerts" className="text-sm text-slate-400 hover:text-white">Alerts</a>
          <a href="/hiring-impact" className="text-sm text-cyan-400 hover:text-cyan-300 font-medium">Hiring Impact</a>
        </nav>
        <main className="p-6">{children}</main>
      </body>
    </html>
  );
}
