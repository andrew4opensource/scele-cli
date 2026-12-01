"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import type { Deadline, Digest } from "@/lib/api";
import { internalHref, isWebUrl } from "@/lib/links";

export function DeadlineList({ items, pending = [] }: { items: Deadline[]; pending?: Digest["pending"] }) {
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card">
      {items.map((item) => {
        const href = internalHref(item.url);
        const unsubmitted = href?.startsWith("/assignment/") && pending.some((p) => href.endsWith(`=${p.cmid}`));
        return (
          <li key={`${item.url}${item.when}${item.name}`} className="flex items-center gap-3 px-4 py-3">
            <div className="min-w-0 flex-1">
              {href ? (
                <Link href={href} className="text-sm font-medium hover:underline">{item.name}</Link>
              ) : isWebUrl(item.url) ? (
                <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium hover:underline">{item.name}</a>
              ) : (
                <span className="text-sm font-medium">{item.name}</span>
              )}
              <p className="text-xs text-muted-foreground">{[item.course, item.when].filter(Boolean).join(" · ")}</p>
            </div>
            {unsubmitted && <Badge variant="destructive">Not submitted</Badge>}
            <Badge variant="outline" className="tabular-nums">{item.due_in}</Badge>
          </li>
        );
      })}
    </ul>
  );
}
