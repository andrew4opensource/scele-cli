"use client";

import { CalendarPlus } from "lucide-react";
import { useState } from "react";
import { Load, PageHeader, useApi } from "@/components/app/common";
import { DeadlineList } from "@/components/app/deadline-list";
import { Button, buttonVariants } from "@/components/ui/button";
import type { Deadline, Digest } from "@/lib/api";

export default function DeadlinesPage() {
  const [days, setDays] = useState(14);
  const deadlines = useApi<Deadline[]>(`/deadlines?days=${days}`);
  const digest = useApi<Digest>(`/today?days=${Math.min(days, 60)}`);
  return (
    <>
      <PageHeader
        title="Deadlines"
        subtitle="Times are in WIB."
        actions={
          <>
            <div role="group" aria-label="Time window" className="flex gap-1">
              {[7, 14, 30, 90].map((value) => (
                <Button key={value} variant={value === days ? "secondary" : "ghost"} aria-pressed={value === days} onClick={() => setDays(value)}>
                  {value} days
                </Button>
              ))}
            </div>
            <a href={`/api/calendar.ics?back=0&ahead=${days}`} className={buttonVariants({ variant: "outline" })} download>
              <CalendarPlus aria-hidden /> Export .ics
            </a>
          </>
        }
      />
      <Load query={deadlines} empty={{ title: "Nothing due", hint: "Try a longer window." }}>
        {(items) => <DeadlineList items={items} pending={digest.data?.pending} />}
      </Load>
    </>
  );
}
