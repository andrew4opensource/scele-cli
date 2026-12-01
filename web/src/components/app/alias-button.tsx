"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Tag } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { send, type Aliases } from "@/lib/api";
import { nickname, useAliases } from "./common";

export function AliasButton({ courseId }: { courseId: string }) {
  const client = useQueryClient();
  const current = nickname(useAliases().data, courseId);
  const [open, setOpen] = useState(false);
  const save = useMutation({
    mutationFn: async (name: string) => {
      let result: Aliases | undefined;
      if (name) result = await send<Aliases>("PUT", "/aliases", { name, course_id: courseId });
      if (current && current !== name.toLowerCase()) {
        result = await send<Aliases>("DELETE", `/aliases?name=${encodeURIComponent(current)}`);
      }
      return result;
    },
    onSuccess: (result) => {
      if (result) client.setQueryData(["/aliases"], result);
      setOpen(false);
    },
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    save.mutate(String(new FormData(event.currentTarget).get("alias") ?? "").trim());
  };
  return (
    <>
      <Button variant="outline" onClick={() => { save.reset(); setOpen(true); }}>
        <Tag aria-hidden />
        {current ?? "Add nickname"}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Course nickname</DialogTitle>
            <DialogDescription>Shared with the CLI, for example `scele grades pbp`. Leave empty to remove it.</DialogDescription>
          </DialogHeader>
          <form onSubmit={submit} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="alias">Nickname</Label>
              <Input id="alias" name="alias" defaultValue={current ?? ""} autoComplete="off" />
            </div>
            {save.isError && <p role="alert" className="text-sm text-destructive">{save.error.message}</p>}
            <DialogFooter>
              <Button type="submit" disabled={save.isPending}>Save</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}
