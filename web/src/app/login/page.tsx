"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useState, type FormEvent } from "react";
import Aurora from "@/components/reactbits/Aurora";
import BlurText from "@/components/reactbits/BlurText";
import { Enter, useIsClient, useMe } from "@/components/app/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { send } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const client = useQueryClient();
  const me = useMe();
  const isClient = useIsClient();
  const { resolvedTheme } = useTheme();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      await send("POST", "/login", { username: form.get("username"), password: form.get("password") });
      client.clear();
      router.replace("/");
    } catch (failure) {
      setError((failure as Error).message);
      setPending(false);
    }
  };

  return (
    <main className="relative grid min-h-dvh place-items-center overflow-hidden p-6">
      {isClient && (
        <div className="pointer-events-none absolute inset-0 opacity-50" aria-hidden>
          <Aurora colorStops={["#2f5fd0", "#6aa8e8", "#6b4fd0"]} speed={0.5} lightMode={resolvedTheme !== "dark"} />
        </div>
      )}
      <Enter className="relative w-full max-w-sm">
        <Card>
          <CardContent className="space-y-5 py-2">
            <div>
              <h1 className="sr-only">Sign in to SCELE</h1>
              <div aria-hidden>
                <BlurText text="Sign in to SCELE" delay={60} distance={12} blur={6} className="text-2xl font-semibold tracking-tight" />
              </div>
              <p className="mt-1 text-sm text-muted-foreground">
                {me.data ? `Your password goes to ${new URL(me.data.base_url).host} and is never saved.` : "Your password is never saved."}
              </p>
            </div>
            <form onSubmit={submit} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="username">Username</Label>
                <Input id="username" name="username" autoComplete="username" required autoFocus />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="password">Password</Label>
                <Input id="password" name="password" type="password" autoComplete="current-password" required />
              </div>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <Button type="submit" size="lg" className="w-full" disabled={pending}>
                {pending ? "Signing in…" : "Sign in"}
              </Button>
            </form>
            <p className="text-xs text-muted-foreground">Accounts that only sign in through SSO cannot be used here.</p>
          </CardContent>
        </Card>
      </Enter>
    </main>
  );
}
