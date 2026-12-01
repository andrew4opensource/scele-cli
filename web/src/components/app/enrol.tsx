"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { Confirm } from "@/components/app/confirm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { send } from "@/lib/api";

export function Enrol({ courseId, name }: { courseId: string; name: string }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState("");
  const enrol = useMutation({
    mutationFn: () => send("POST", `/courses/${courseId}/enrol`, { key }),
    onSuccess: () => {
      setOpen(false);
      toast.success(`Enrolled in ${name}`);
      client.invalidateQueries();
    },
  });
  return (
    <>
      <Button onClick={() => setOpen(true)}>Enrol in this course</Button>
      <Confirm
        open={open}
        onOpenChange={setOpen}
        title="Enrol in this course?"
        description={`You will be added to ${name} on SCELE.`}
        confirmLabel="Enrol"
        pending={enrol.isPending}
        onConfirm={() => enrol.mutate()}
      >
        <div className="space-y-1.5">
          <Label htmlFor="key">Enrolment key (only if the course asks for one)</Label>
          <Input id="key" value={key} onChange={(event) => setKey(event.target.value)} autoComplete="off" />
        </div>
        {enrol.isError && <p role="alert" className="text-sm text-destructive">{enrol.error.message}</p>}
      </Confirm>
    </>
  );
}
