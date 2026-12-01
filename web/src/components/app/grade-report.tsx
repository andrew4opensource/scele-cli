"use client";

import { useState, type FormEvent } from "react";
import CountUp from "@/components/reactbits/CountUp";
import { Load, RichText, useApi } from "@/components/app/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { Grade, GradeSummary } from "@/lib/api";

function Stat({ label, value }: { label: string; value: number | null }) {
  return (
    <Card>
      <CardContent>
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="text-3xl font-semibold tabular-nums">
          {value === null ? "—" : <CountUp to={value} decimals={Number.isInteger(value) ? 0 : 2} duration={0.3} suffix="%" />}
        </p>
      </CardContent>
    </Card>
  );
}

export function GradeReport({ courseId }: { courseId: string }) {
  const [target, setTarget] = useState("");
  const query = useApi<{ items: Grade[]; summary: GradeSummary }>(`/courses/${courseId}/grades${target ? `?target=${target}` : ""}`);

  const calculate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setTarget(String(new FormData(event.currentTarget).get("target") ?? ""));
  };

  return (
    <div className="space-y-4">
      <form onSubmit={calculate} className="flex flex-wrap items-end gap-2">
        <div className="space-y-1.5">
          <Label htmlFor="target">Target course grade (%)</Label>
          <Input id="target" name="target" type="number" min={0} max={100} step="any" defaultValue={target} className="w-40" />
        </div>
        <Button type="submit" variant="outline">Calculate</Button>
      </form>
      <Load query={query} isEmpty={(data) => data.items.length === 0} empty={{ title: "No grade items yet" }}>
        {({ items, summary }) => (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label="Current, on graded work" value={summary.current_percent} />
              <Stat label="Best still possible" value={summary.max_possible_percent} />
              <Stat label="Needed on the rest" value={summary.needed_percent_on_remaining} />
            </div>
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {summary.target !== null && summary.achievable !== null &&
                (summary.achievable ? `${summary.target}% is still achievable. ` : `${summary.target}% is no longer achievable. `)}
              {summary.items_graded} of {summary.items_total} items graded. {summary.note}.
            </p>
            <div className="overflow-x-auto rounded-xl border bg-card">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Item</TableHead>
                    <TableHead>Grade</TableHead>
                    <TableHead>Range</TableHead>
                    <TableHead>Percentage</TableHead>
                    <TableHead>Weight</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {items.map((grade, index) => (
                    <TableRow key={index} className={grade.type === "course" ? "font-medium" : undefined}>
                      <TableCell className="whitespace-normal">
                        {grade.item}
                        {grade.feedback_html && (
                          <div className="mt-1 text-muted-foreground">
                            <RichText html={grade.feedback_html} fallback={grade.feedback} />
                          </div>
                        )}
                      </TableCell>
                      <TableCell className="tabular-nums">{grade.grade || "—"}</TableCell>
                      <TableCell className="tabular-nums">{grade.range}</TableCell>
                      <TableCell className="tabular-nums">{grade.percentage}</TableCell>
                      <TableCell className="tabular-nums">{grade.weight}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </div>
        )}
      </Load>
    </div>
  );
}
