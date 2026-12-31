import type { ReactNode } from "react";

export function EmptyPage({ title, body, cta }: { title: string; body: string; cta?: ReactNode }) {
  return (
    <div className="page">
      <h1 className="page-title">{title}</h1>
      {body && <p className="mt-3 max-w-xl leading-7 text-ink-400">{body}</p>}
      {cta}
    </div>
  );
}
