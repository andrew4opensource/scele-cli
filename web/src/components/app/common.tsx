"use client";

import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { AlertCircle, Inbox } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useMemo, useSyncExternalStore, type ReactNode } from "react";
import AnimatedContent from "@/components/reactbits/AnimatedContent";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api, type Aliases, type Course, type Me } from "@/lib/api";
import { sanitize } from "@/lib/sanitize";

export const useApi = <T,>(path: string, enabled = true) =>
  useQuery<T>({ queryKey: [path], queryFn: ({ signal }) => api<T>(path, { signal }), enabled });

export const useMe = () => useApi<Me>("/me");
export const useCourses = () => useApi<Course[]>("/courses");
export const useAliases = () => useApi<Aliases>("/aliases");

export const nickname = (aliases: Aliases | undefined, courseId: string) =>
  Object.keys(aliases ?? {}).find((name) => aliases?.[name] === courseId);

export const useIsClient = () =>
  useSyncExternalStore(
    () => () => {},
    () => true,
    () => false,
  );

export function Enter({ children, delay = 0, className }: { children: ReactNode; delay?: number; className?: string }) {
  return (
    <AnimatedContent trigger="mount" distance={10} duration={0.28} delay={delay} ease="power2.out" className={className}>
      {children}
    </AnimatedContent>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-balance">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted-foreground">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center gap-1 rounded-xl border border-dashed px-4 py-10 text-center">
      <Inbox className="mb-1 size-5 text-muted-foreground" aria-hidden />
      <p className="text-sm font-medium">{title}</p>
      {hint && <p className="text-sm text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function ErrorNote({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <Alert variant="destructive">
      <AlertCircle aria-hidden />
      <AlertTitle>Something went wrong</AlertTitle>
      <AlertDescription>
        <p>{message}</p>
        {retry && (
          <Button variant="outline" size="sm" className="mt-2" onClick={retry}>
            Try again
          </Button>
        )}
      </AlertDescription>
    </Alert>
  );
}

export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-14 w-full rounded-xl" />
      ))}
    </div>
  );
}

export function Load<T>({
  query,
  rows,
  isEmpty,
  empty,
  children,
}: {
  query: UseQueryResult<T>;
  rows?: number;
  isEmpty?: (data: T) => boolean;
  empty?: { title: string; hint?: string };
  children: (data: T) => ReactNode;
}) {
  if (query.data === undefined) {
    if (query.isError) return <ErrorNote message={query.error.message} retry={() => query.refetch()} />;
    return <Loading rows={rows} />;
  }
  const blank = isEmpty ? isEmpty(query.data) : Array.isArray(query.data) && query.data.length === 0;
  return (
    <>
      {query.isError && (
        <div className="mb-3">
          <ErrorNote message={`Showing saved data. ${query.error.message}`} retry={() => query.refetch()} />
        </div>
      )}
      {blank && empty ? <Empty {...empty} /> : <Enter>{children(query.data)}</Enter>}
    </>
  );
}

export function RichText({ html, fallback }: { html: string; fallback?: string }) {
  const base = useMe().data?.base_url;
  const isClient = useIsClient();
  const clean = useMemo(() => (isClient && base && html ? sanitize(html, base) : ""), [isClient, base, html]);
  if (!clean) return fallback ? <p className="text-sm whitespace-pre-line">{fallback}</p> : null;
  return <div className="rich" dangerouslySetInnerHTML={{ __html: clean }} />;
}

function WithId({ children }: { children: (id: string, params: URLSearchParams) => ReactNode }) {
  const params = useSearchParams();
  const id = params.get("id") ?? "";
  if (!/^\d+$/.test(id)) return <Empty title="Nothing to show" hint="This link is missing an id." />;
  return <div key={id}>{children(id, new URLSearchParams(params.toString()))}</div>;
}

export function IdPage({ children }: { children: (id: string, params: URLSearchParams) => ReactNode }) {
  return (
    <Suspense fallback={<Loading />}>
      <WithId>{children}</WithId>
    </Suspense>
  );
}
