"use client";

import { CalendarPlus, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Load, PageHeader, useApi, useIsClient, Loading } from "@/components/app/common";
import { Button, buttonVariants } from "@/components/ui/button";
import type { CalendarEvent } from "@/lib/api";
import { cn } from "@/lib/utils";

const DAY = 86_400_000;
const pad = (n: number) => String(n).padStart(2, "0");
const todayInWib = () => new Date(Date.now() + 7 * 3_600_000).toISOString().slice(0, 10);

function Month() {
  const today = todayInWib();
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState(today);
  const [now] = useState(() => Date.now());
  const first = new Date(Date.UTC(Number(today.slice(0, 4)), Number(today.slice(5, 7)) - 1 + offset, 1));
  const year = first.getUTCFullYear();
  const month = first.getUTCMonth();
  const length = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7;
  const prefix = `${year}-${pad(month + 1)}`;
  const clamp = (n: number) => Math.min(400, Math.max(0, Math.ceil(n)));
  const back = clamp((now - first.getTime()) / DAY + 1);
  const ahead = clamp((Date.UTC(year, month + 1, 1) - now) / DAY + 1);
  const query = useApi<CalendarEvent[]>(`/calendar?back=${back}&ahead=${ahead}`);
  const title = first.toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
  const move = (by: number) => {
    const next = new Date(Date.UTC(year, month + by, 1)).toISOString().slice(0, 10);
    setOffset(offset + by);
    setSelected(next.slice(0, 7) === today.slice(0, 7) ? today : next);
  };

  return (
    <>
      <PageHeader
        title="Calendar"
        subtitle="Times are in WIB."
        actions={
          <>
            <Button variant="ghost" size="icon" aria-label="Previous month" disabled={offset <= -12} onClick={() => move(-1)}><ChevronLeft aria-hidden /></Button>
            <span className="min-w-36 text-center text-sm font-medium" aria-live="polite">{title}</span>
            <Button variant="ghost" size="icon" aria-label="Next month" disabled={offset >= 12} onClick={() => move(1)}><ChevronRight aria-hidden /></Button>
            <a href="/api/calendar.ics?back=7&ahead=120" className={buttonVariants({ variant: "outline" })} download>
              <CalendarPlus aria-hidden /> Export .ics
            </a>
          </>
        }
      />
      <Load query={query}>
        {(events) => {
          const on = (date: string) => events.filter((e) => e.when.startsWith(date));
          const chosen = on(selected);
          return (
            <div className="space-y-4">
              <div className="grid grid-cols-7 gap-px overflow-hidden rounded-xl border bg-border">
                {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
                  <div key={d} className="bg-card py-2 text-center text-xs font-medium text-muted-foreground">{d}</div>
                ))}
                {Array.from({ length: lead }, (_, i) => <div key={`lead-${i}`} className="bg-muted/40" />)}
                {Array.from({ length }, (_, i) => {
                  const date = `${prefix}-${pad(i + 1)}`;
                  const items = on(date);
                  return (
                    <button
                      key={date}
                      type="button"
                      onClick={() => setSelected(date)}
                      aria-pressed={date === selected}
                      aria-label={`${date}, ${items.length} events`}
                      className={cn("flex min-h-24 flex-col items-stretch gap-1 bg-card p-1.5 text-left outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset", date === selected && "bg-accent")}
                    >
                      <span className={cn("grid size-6 place-items-center rounded-full text-xs tabular-nums", date === today && "bg-primary font-semibold text-primary-foreground")}>{i + 1}</span>
                      {items.slice(0, 2).map((e) => (
                        <span key={e.id} className="truncate rounded bg-primary/10 px-1 text-xs">{e.name}</span>
                      ))}
                      {items.length > 2 && <span className="text-xs text-muted-foreground">+{items.length - 2} more</span>}
                    </button>
                  );
                })}
              </div>
              <section aria-live="polite" className="rounded-xl border bg-card p-4">
                <h2 className="mb-2 text-sm font-semibold">{selected}</h2>
                {chosen.length === 0 && <p className="text-sm text-muted-foreground">No events.</p>}
                <ul className="space-y-2">
                  {chosen.map((e) => (
                    <li key={e.id} className="text-sm">
                      <span className="font-medium">{e.name}</span>
                      <span className="block text-xs text-muted-foreground">
                        {e.when} · {e.type}
                        {/^\d+$/.test(e.course_id) && e.course_id !== "1" && (
                          <> · <Link href={`/course/?id=${e.course_id}`} className="text-primary hover:underline">Open course</Link></>
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          );
        }}
      </Load>
    </>
  );
}

export default function CalendarPage() {
  return useIsClient() ? <Month /> : <Loading />;
}
