"use client";

import Markdown from "react-markdown";

export function Prose({ children }: { children: string }) {
  return (
    <div className="prose-custom">
      <Markdown
        components={{
          p: ({ children }) => (
            <p className="text-sm text-slate-300 leading-relaxed mb-3">{children}</p>
          ),
          strong: ({ children }) => (
            <strong className="text-white font-semibold">{children}</strong>
          ),
          em: ({ children }) => (
            <em className="text-slate-200">{children}</em>
          ),
          ul: ({ children }) => (
            <ul className="list-disc list-inside space-y-1 mb-3 text-sm text-slate-300">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal list-inside space-y-1 mb-3 text-sm text-slate-300">{children}</ol>
          ),
          li: ({ children }) => (
            <li className="text-sm text-slate-300">{children}</li>
          ),
          code: ({ children }) => (
            <code className="text-xs font-mono text-cyan-400 bg-slate-800 px-1 py-0.5 rounded">{children}</code>
          ),
        }}
      >
        {children}
      </Markdown>
    </div>
  );
}
