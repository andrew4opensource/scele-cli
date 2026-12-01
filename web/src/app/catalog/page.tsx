"use client";

import { ChevronRight, Folder } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Load, Loading, PageHeader, useApi } from "@/components/app/common";
import { Button } from "@/components/ui/button";
import type { Category, Course } from "@/lib/api";

function Catalog() {
  const router = useRouter();
  const raw = useSearchParams().get("category") ?? "0";
  const parent = /^\d+$/.test(raw) ? raw : "0";
  const categories = useApi<Category[]>(`/categories?parent=${parent}`);
  const courses = useApi<Course[]>(`/categories/${parent}/courses`, parent !== "0");
  const list = "divide-y overflow-hidden rounded-xl border bg-card";
  return (
    <>
      <PageHeader
        title="Catalog"
        subtitle="Browse course categories."
        actions={parent !== "0" && (
          <>
            <Button variant="ghost" onClick={() => router.back()}>Back</Button>
            <Button variant="outline" onClick={() => router.push("/catalog/")}>All categories</Button>
          </>
        )}
      />
      <div className="space-y-5">
        <Load query={categories} empty={parent === "0" ? { title: "No categories" } : undefined}>
          {(items) => items.length > 0 && (
            <ul className={list}>
              {items.map((item) => (
                <li key={item.id}>
                  <Link href={`/catalog/?category=${item.id}`} className="flex items-center gap-3 px-4 py-3 text-sm font-medium hover:bg-muted">
                    <Folder className="size-4 text-muted-foreground" aria-hidden />
                    <span className="flex-1">{item.name}</span>
                    <span className="text-xs font-normal text-muted-foreground">{item.course_count ?? 0} courses</span>
                    <ChevronRight className="size-4 text-muted-foreground" aria-hidden />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Load>
        {parent !== "0" && (
          <Load query={courses} empty={{ title: "No courses directly in this category" }}>
            {(items) => (
              <ul className={list}>
                {items.map((course) => (
                  <li key={course.id}>
                    <Link href={`/course/?id=${course.id}`} className="block px-4 py-3 hover:bg-muted">
                      <span className="block text-sm font-medium">{course.name}</span>
                      <span className="block text-xs text-muted-foreground">{course.shortname}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Load>
        )}
      </div>
    </>
  );
}

export default function CatalogPage() {
  return (
    <Suspense fallback={<Loading />}>
      <Catalog />
    </Suspense>
  );
}
