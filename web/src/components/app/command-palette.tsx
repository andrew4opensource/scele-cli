"use client";

import { BookOpen, Moon, Sun } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect } from "react";
import { Command, CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { nickname, useAliases, useCourses } from "./common";
import { NAV } from "./nav";

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const router = useRouter();
  const courses = useCourses().data ?? [];
  const aliases = useAliases().data;
  const { resolvedTheme, setTheme } = useTheme();

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === "k" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  const run = (action: () => void) => {
    onOpenChange(false);
    action();
  };

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Jump to" description="Search courses and pages">
      <Command>
        <CommandInput placeholder="Jump to a course or page…" />
        <CommandList>
          <CommandEmpty>No matches.</CommandEmpty>
          <CommandGroup heading="Courses">
            {courses.map((course) => {
              const alias = nickname(aliases, course.id);
              return (
                <CommandItem
                  key={course.id}
                  value={`${course.shortname} ${course.name} ${alias ?? ""} ${course.id}`}
                  onSelect={() => run(() => router.push(`/course/?id=${course.id}`))}
                >
                  <BookOpen aria-hidden />
                  <span className="truncate">{course.name}</span>
                  <span className="ml-auto text-xs text-muted-foreground">{alias ?? course.shortname}</span>
                </CommandItem>
              );
            })}
          </CommandGroup>
          <CommandGroup heading="Pages">
            {NAV.map(({ href, label, icon: Icon }) => (
              <CommandItem key={href} value={label} onSelect={() => run(() => router.push(href))}>
                <Icon aria-hidden />
                {label}
              </CommandItem>
            ))}
            <CommandItem value="Toggle light dark theme" onSelect={() => run(() => setTheme(resolvedTheme === "dark" ? "light" : "dark"))}>
              {resolvedTheme === "dark" ? <Sun aria-hidden /> : <Moon aria-hidden />}
              Toggle theme
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>
    </CommandDialog>
  );
}
