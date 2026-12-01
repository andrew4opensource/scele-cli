"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ChevronDown, ClipboardList, ExternalLink, FileText, FolderOpen, HelpCircle, Link2, MessagesSquare, Puzzle } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import type { Activity, Section } from "@/lib/api";
import { isWebUrl, resourceHref } from "@/lib/links";
import { cn } from "@/lib/utils";
import { RichText } from "./common";

gsap.registerPlugin(useGSAP);

const ICONS: Record<string, typeof FileText> = {
  assign: ClipboardList, forum: MessagesSquare, resource: FileText, folder: FolderOpen, quiz: HelpCircle, url: Link2,
};

function ActivityRow({ activity, courseId }: { activity: Activity; courseId: string }) {
  const Icon = ICONS[activity.type] ?? Puzzle;
  const row = "flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 text-sm outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50";
  const body = (external: boolean) => (
    <>
      <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
      <span className="min-w-0 flex-1">{activity.name}</span>
      {external && (
        <Badge variant="outline">
          {activity.type} on SCELE <ExternalLink aria-hidden />
        </Badge>
      )}
    </>
  );
  const internal =
    activity.type === "assign" ? `/assignment/?id=${activity.cmid}`
    : activity.type === "forum" ? `/forum/?id=${activity.cmid}&course=${courseId}`
    : activity.type === "folder" ? `/course/?id=${courseId}&tab=resources`
    : null;
  if (internal) return <Link href={internal} className={row}>{body(false)}</Link>;
  if (activity.type === "resource") {
    return <a href={resourceHref(activity.cmid)} target="_blank" rel="noopener noreferrer" className={row}>{body(false)}</a>;
  }
  if (isWebUrl(activity.url)) {
    return <a href={activity.url} target="_blank" rel="noopener noreferrer" className={row}>{body(true)}</a>;
  }
  return <div className={row}>{body(false)}</div>;
}

export function OutlineSection({ section, courseId }: { section: Section; courseId: string }) {
  const [open, setOpen] = useState(true);
  const panel = useRef<HTMLDivElement>(null);
  const first = useRef(true);

  useGSAP(
    () => {
      const el = panel.current;
      if (!el) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const instant = first.current || reduce;
      first.current = false;
      gsap.to(el, {
        height: open ? "auto" : 0,
        autoAlpha: open ? 1 : 0,
        duration: instant ? 0 : 0.25,
        ease: "power2.out",
        overwrite: true,
      });
    },
    { dependencies: [open] },
  );

  return (
    <section className="rounded-xl border bg-card">
      <h2>
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="flex w-full items-center gap-2 rounded-xl px-4 py-3 text-left text-sm font-semibold outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <span className="flex-1">{section.name || "Section"}</span>
          <span className="text-xs font-normal text-muted-foreground">{section.activities.length} items</span>
          <ChevronDown className={cn("size-4 text-muted-foreground transition-transform", open && "rotate-180")} aria-hidden />
        </button>
      </h2>
      <div ref={panel} className="overflow-hidden">
        <div className="px-2 pb-2">
          {section.summary_html && (
            <div className="px-2 pb-2">
              <RichText html={section.summary_html} fallback={section.summary} />
            </div>
          )}
          {section.activities.map((activity) => (
            <ActivityRow key={activity.cmid} activity={activity} courseId={courseId} />
          ))}
        </div>
      </div>
    </section>
  );
}
