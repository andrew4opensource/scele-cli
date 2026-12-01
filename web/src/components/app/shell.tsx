"use client";

import { useIsFetching, useQueryClient } from "@tanstack/react-query";
import { Command as CommandIcon, LogOut, Moon, RefreshCw, Sun } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useState, type ReactNode } from "react";
import { toast } from "sonner";
import ShinyText from "@/components/reactbits/ShinyText";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { send } from "@/lib/api";
import { cn } from "@/lib/utils";
import { CommandPalette } from "./command-palette";
import { ErrorNote, Loading, nickname, useAliases, useCourses, useIsClient, useMe } from "./common";
import { NAV } from "./nav";

function useHeartbeat() {
  useEffect(() => {
    let last = 0;
    const beat = () => {
      if (document.visibilityState !== "visible" || Date.now() - last < 60_000) return;
      last = Date.now();
      send("POST", "/heartbeat").catch(() => {});
    };
    const events = ["pointerdown", "pointermove", "keydown", "wheel"] as const;
    events.forEach((name) => window.addEventListener(name, beat, { passive: true }));
    beat();
    return () => events.forEach((name) => window.removeEventListener(name, beat));
  }, []);
}

function ThemeButton() {
  const { resolvedTheme, setTheme } = useTheme();
  const dark = useIsClient() && resolvedTheme === "dark";
  return (
    <Button variant="ghost" size="icon" aria-label={dark ? "Use light theme" : "Use dark theme"} onClick={() => setTheme(dark ? "light" : "dark")}>
      {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </Button>
  );
}

function Sidebar({ pathname }: { pathname: string }) {
  const courses = useCourses().data ?? [];
  const aliases = useAliases().data;
  const item = "flex min-h-8 items-center gap-2.5 rounded-lg px-2.5 text-sm outline-none hover:bg-sidebar-accent focus-visible:ring-3 focus-visible:ring-ring/50";
  return (
    <aside className="sticky top-0 flex h-dvh w-60 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground">
      <Link href="/" className="flex items-center gap-2 px-5 pt-5 pb-4">
        <span className="text-lg font-semibold tracking-tight">SCELE</span>
        <Badge variant="outline">
          <ShinyText text="beta" color="var(--muted-foreground)" shineColor="var(--foreground)" speed={3} />
        </Badge>
      </Link>
      <nav aria-label="Main" className="space-y-0.5 px-3">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link key={href} href={href} aria-current={active ? "page" : undefined} className={cn(item, active && "bg-sidebar-accent font-medium")}>
              <Icon className="size-4" aria-hidden />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="mt-5 min-h-0 flex-1 overflow-y-auto px-3 pb-4">
        <p className="px-2.5 pb-1 text-xs font-medium text-muted-foreground">My courses</p>
        {courses.map((course) => (
          <Link key={course.id} href={`/course/?id=${course.id}`} className={item} title={course.name}>
            <span className="truncate">{nickname(aliases, course.id) ?? course.shortname ?? course.name}</span>
          </Link>
        ))}
      </div>
    </aside>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const client = useQueryClient();
  const me = useMe();
  const fetching = useIsFetching();
  const [palette, setPalette] = useState(false);
  const onLogin = pathname.startsWith("/login");
  const signedOut = me.data?.authenticated === false;
  useHeartbeat();

  useEffect(() => {
    const expire = () => {
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== "/me" });
      client.setQueryData(["/me"], (old: object | undefined) => old && { ...old, authenticated: false });
    };
    window.addEventListener("scele:unauthenticated", expire);
    return () => window.removeEventListener("scele:unauthenticated", expire);
  }, [client]);

  useEffect(() => {
    if (signedOut && !onLogin) router.replace("/login/");
  }, [signedOut, onLogin, router]);

  if (onLogin) return <>{children}</>;
  if (!me.data?.authenticated) {
    return (
      <main className="mx-auto w-full max-w-md p-8">
        {me.isError ? <ErrorNote message={me.error.message} retry={() => me.refetch()} /> : <Loading rows={3} />}
      </main>
    );
  }

  const logout = async () => {
    try {
      await send("POST", "/logout");
      client.clear();
      router.replace("/login/");
    } catch (error) {
      toast.error((error as Error).message);
    }
  };

  return (
    <div className="flex min-h-dvh">
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-primary-foreground">
        Skip to content
      </a>
      <Sidebar pathname={pathname} />
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b bg-background/85 px-6 backdrop-blur">
          <Button variant="outline" className="w-64 justify-start text-muted-foreground" onClick={() => setPalette(true)}>
            <CommandIcon aria-hidden />
            Jump to…
            <kbd className="ml-auto font-sans text-xs">⌘K / Ctrl K</kbd>
          </Button>
          <div className="ml-auto flex items-center gap-1">
            <span className="mr-2 text-sm text-muted-foreground">
              {me.data.user}
              {me.data.profile !== "default" && ` · ${me.data.profile}`}
            </span>
            <Button variant="ghost" size="icon" aria-label="Refresh" onClick={() => client.invalidateQueries()}>
              <RefreshCw className={cn(fetching > 0 && "animate-spin")} aria-hidden />
            </Button>
            <ThemeButton />
            <Button variant="ghost" size="icon" aria-label="Sign out" onClick={logout}>
              <LogOut aria-hidden />
            </Button>
          </div>
        </div>
        <main id="content" className="mx-auto w-full max-w-5xl flex-1 p-6 pb-16">
          {children}
        </main>
      </div>
      <CommandPalette open={palette} onOpenChange={setPalette} />
    </div>
  );
}
