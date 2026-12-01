"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useTheme } from "next-themes";
import { useState } from "react";
import BlurText from "@/components/reactbits/BlurText";
import SpotlightCard from "@/components/reactbits/SpotlightCard";
import { DeadlineList } from "@/components/app/deadline-list";
import { Enter, Load, RichText, nickname, useAliases, useApi, useCourses, useMe } from "@/components/app/common";
import { Badge } from "@/components/ui/badge";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Progress } from "@/components/ui/progress";
import type { Announcement, Digest } from "@/lib/api";
import { cn } from "@/lib/utils";

function AnnouncementItem({ item, initiallyOpen }: { item: Announcement; initiallyOpen: boolean }) {
  const [open, setOpen] = useState(initiallyOpen);
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="border-b last:border-b-0">
      <CollapsibleTrigger className="flex w-full items-start gap-3 px-4 py-3 text-left outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50">
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-medium">{item.subject}</span>
          <span className="block text-xs text-muted-foreground">
            {item.author} · {item.date}
          </span>
        </span>
        <ChevronDown className={cn("mt-1 size-4 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} aria-hidden />
      </CollapsibleTrigger>
      <CollapsibleContent className="px-4 pb-4">
        <Enter>
          <RichText html={item.body_html} fallback={item.body} />
        </Enter>
      </CollapsibleContent>
    </Collapsible>
  );
}

export default function HomePage() {
  const me = useMe();
  const courses = useCourses();
  const aliases = useAliases().data;
  const announcements = useApi<Announcement[]>("/announcements");
  const digest = useApi<Digest>("/today?days=7");
  const { resolvedTheme } = useTheme();
  const firstName = me.data?.user?.split(" ")[0] ?? "";

  return (
    <div className="space-y-10">
      <header>
        <h1 className="sr-only">Hello, {firstName}</h1>
        <div aria-hidden>
          <BlurText key={firstName} text={`Hello, ${firstName}`} delay={50} distance={10} blur={5} className="text-2xl font-semibold tracking-tight" />
        </div>
      </header>

      <section aria-labelledby="due">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 id="due" className="text-base font-semibold">Due in the next 7 days</h2>
          <Link href="/deadlines/" className="text-sm text-primary hover:underline">All deadlines</Link>
        </div>
        <Load query={digest} rows={2} isEmpty={(data) => data.deadlines.length === 0} empty={{ title: "Nothing due this week" }}>
          {(data) => <DeadlineList items={data.deadlines.slice(0, 5)} pending={data.pending} />}
        </Load>
      </section>

      <section aria-labelledby="courses">
        <h2 id="courses" className="mb-3 text-base font-semibold">My courses</h2>
        <Load query={courses} empty={{ title: "No courses yet", hint: "Find one in the catalog." }}>
          {(list) => (
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((course) => (
                <li key={course.id}>
                  <Link href={`/course/?id=${course.id}`} className="block h-full rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
                    <SpotlightCard
                      theme={resolvedTheme === "dark" ? "dark" : "light"}
                      spotlightColor={resolvedTheme === "dark" ? "#8fb2ff" : "#3b5bdb"}
                      className="flex h-full flex-col gap-3 !rounded-xl border !p-4 ![background-color:var(--card)] ![box-shadow:none]"
                    >
                      <Badge variant="secondary" className="self-start">{nickname(aliases, course.id) ?? course.shortname}</Badge>
                      <p className="flex-1 text-sm font-medium text-balance">{course.name}</p>
                      {course.progress !== null && (
                        <div className="flex items-center gap-2">
                          <Progress value={course.progress} aria-label={`${course.name} progress`} className="flex-1" />
                          <span className="text-xs tabular-nums text-muted-foreground">{Math.round(course.progress)}%</span>
                        </div>
                      )}
                    </SpotlightCard>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Load>
      </section>

      <section aria-labelledby="news">
        <h2 id="news" className="mb-3 text-base font-semibold">Site announcements</h2>
        <Load query={announcements} empty={{ title: "No announcements" }}>
          {(list) => (
            <div className="overflow-hidden rounded-xl border bg-card">
              {list.map((item, index) => (
                <AnnouncementItem key={item.permalink} item={item} initiallyOpen={index === 0} />
              ))}
            </div>
          )}
        </Load>
      </section>
    </div>
  );
}
