"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Empty, Load, PageHeader, useApi, useCourses } from "@/components/app/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import type { SearchHit } from "@/lib/api";
import { internalHref, isWebUrl } from "@/lib/links";

export default function SearchPage() {
  const courses = useCourses().data ?? [];
  const [forums, setForums] = useState(false);
  const [request, setRequest] = useState("");
  const results = useApi<SearchHit[]>(`/search?${request}`, request !== "");

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const params = new URLSearchParams({ q: String(form.get("q") ?? "").trim() });
    if (form.get("course")) params.set("course", String(form.get("course")));
    if (forums) params.set("forums", "1");
    if (params.get("q")) setRequest(params.toString());
  };

  return (
    <>
      <PageHeader title="Search" subtitle="Activities and assignments in your courses." />
      <form onSubmit={submit} role="search" className="mb-5 flex flex-wrap items-end gap-3">
        <div className="min-w-64 flex-1 space-y-1.5">
          <Label htmlFor="q">Search for</Label>
          <Input id="q" name="q" type="search" required />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="course">Course</Label>
          <select id="course" name="course" className="h-8 max-w-64 rounded-lg border border-input bg-background px-2 text-sm">
            <option value="">All my courses</option>
            {courses.map((c) => <option key={c.id} value={c.id}>{c.shortname || c.name}</option>)}
          </select>
        </div>
        <div className="flex h-8 items-center gap-2">
          <Switch id="forums" checked={forums} onCheckedChange={setForums} />
          <Label htmlFor="forums">Include forums (slower)</Label>
        </div>
        <Button type="submit">Search</Button>
      </form>
      {request === "" ? (
        <Empty title="Type something to search" />
      ) : (
        <Load query={results} empty={{ title: "No matches" }}>
          {(hits) => (
            <ul className="divide-y overflow-hidden rounded-xl border bg-card">
              {hits.map((hit, index) => {
                const href = internalHref(hit.url);
                return (
                  <li key={index} className="flex items-center gap-3 px-4 py-3">
                    <div className="min-w-0 flex-1">
                      {href ? (
                        <Link href={href} className="text-sm font-medium hover:underline">{hit.name}</Link>
                      ) : isWebUrl(hit.url) ? (
                        <a href={hit.url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium hover:underline">{hit.name}</a>
                      ) : (
                        <span className="text-sm font-medium">{hit.name}</span>
                      )}
                      <p className="truncate text-xs text-muted-foreground">{[hit.course, hit.snippet].filter(Boolean).join(" · ")}</p>
                    </div>
                    <Badge variant="outline">{hit.kind}</Badge>
                  </li>
                );
              })}
            </ul>
          )}
        </Load>
      )}
    </>
  );
}
