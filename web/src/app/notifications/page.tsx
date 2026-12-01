"use client";

import Link from "next/link";
import { useState } from "react";
import { Load, PageHeader, RichText, useApi } from "@/components/app/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Change, Notification } from "@/lib/api";
import { internalHref, isWebUrl } from "@/lib/links";

function Inbox() {
  const query = useApi<Notification[]>("/notifications");
  return (
    <Load query={query} empty={{ title: "No notifications" }}>
      {(items) => (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card">
          {items.map((item) => (
            <li key={item.id} className="px-4 py-3">
              <div className="flex items-center gap-2">
                <h2 className="flex-1 text-sm font-medium">{item.subject}</h2>
                {!item.read && <Badge>Unread</Badge>}
              </div>
              <p className="mb-1 text-xs text-muted-foreground">{item.time}</p>
              <RichText html={item.text_html} fallback={item.text} />
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function Changes() {
  const [hours, setHours] = useState(48);
  const query = useApi<Change[]>(`/since?hours=${hours}`);
  return (
    <div className="space-y-3">
      <div role="group" aria-label="Time window" className="flex gap-1">
        {[[24, "Last day"], [48, "2 days"], [168, "Week"]].map(([value, label]) => (
          <Button key={value} variant={value === hours ? "secondary" : "ghost"} aria-pressed={value === hours} onClick={() => setHours(Number(value))}>
            {label}
          </Button>
        ))}
      </div>
      <Load query={query} empty={{ title: "Nothing changed" }}>
        {(items) => (
          <ul className="divide-y overflow-hidden rounded-xl border bg-card">
            {items.map((item, index) => {
              const href = internalHref(item.url);
              return (
                <li key={index} className="flex items-center gap-3 px-4 py-3">
                  <div className="min-w-0 flex-1">
                    {href ? (
                      <Link href={href} className="text-sm font-medium hover:underline">{item.name}</Link>
                    ) : isWebUrl(item.url) ? (
                      <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium hover:underline">{item.name}</a>
                    ) : (
                      <span className="text-sm font-medium">{item.name}</span>
                    )}
                    <p className="text-xs text-muted-foreground">{[item.course, item.detail].filter(Boolean).join(" · ")}</p>
                  </div>
                  <Badge variant="outline">{item.kind}</Badge>
                </li>
              );
            })}
          </ul>
        )}
      </Load>
    </div>
  );
}

export default function NotificationsPage() {
  return (
    <>
      <PageHeader title="Notifications" />
      <Tabs defaultValue="inbox" className="gap-4">
        <TabsList>
          <TabsTrigger value="inbox">Inbox</TabsTrigger>
          <TabsTrigger value="changes">What changed</TabsTrigger>
        </TabsList>
        <TabsContent value="inbox"><Inbox /></TabsContent>
        <TabsContent value="changes"><Changes /></TabsContent>
      </Tabs>
    </>
  );
}
