"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { IdPage, Load, PageHeader, RichText, useApi } from "@/components/app/common";
import { Confirm } from "@/components/app/confirm";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { send, uploadFile, type AssignmentInfo, type AssignmentStatus, type SubmitPreview } from "@/lib/api";
import { fileHref, formatBytes } from "@/lib/links";

const MAX_BYTES = 200 * 1024 * 1024;

function FileLink({ url, name, size }: { url: string; name: string; size?: number }) {
  return (
    <a href={fileHref(url)} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 text-sm hover:underline">
      <Download className="size-4 text-muted-foreground" aria-hidden />
      <span className="break-all">{name}</span>
      <span className="text-xs text-muted-foreground">{formatBytes(size)}</span>
    </a>
  );
}

function Submission({ cmid }: { cmid: string }) {
  const client = useQueryClient();
  const [kind, setKind] = useState("file");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [intent, setIntent] = useState<"draft" | "final" | null>(null);
  const params = kind === "file"
    ? `type=file&name=${encodeURIComponent(file?.name ?? "")}&bytes=${file?.size ?? 0}`
    : `type=text&chars=${text.length}`;
  const preview = useApi<SubmitPreview>(`/assignments/${cmid}/preview?${params}`, intent !== null);
  const ready = kind === "file" ? !!file && file.size > 0 && file.size <= MAX_BYTES : !!text.trim();
  const submit = useMutation({
    mutationFn: (final: boolean) =>
      kind === "file" && file
        ? uploadFile(`/assignments/${cmid}/submission?final=${final ? 1 : 0}`, file)
        : send("POST", `/assignments/${cmid}/submission`, { text, final }),
    onSuccess: (_, final) => {
      setIntent(null);
      toast.success(final ? "Submitted for grading" : "Draft saved");
      client.invalidateQueries({ queryKey: [`/assignments/${cmid}`] });
    },
  });
  const open = (next: "draft" | "final") => {
    submit.reset();
    client.removeQueries({ queryKey: [`/assignments/${cmid}/preview?${params}`] });
    setIntent(next);
  };
  const data = preview.data;

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Submit your work</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <Tabs value={kind} onValueChange={(value) => setKind(String(value))} className="gap-3">
          <TabsList>
            <TabsTrigger value="file">File</TabsTrigger>
            <TabsTrigger value="text">Online text</TabsTrigger>
          </TabsList>
          <TabsContent value="file" keepMounted className="space-y-1.5 data-[hidden]:hidden">
            <Label htmlFor="file">File to upload (up to 200 MB)</Label>
            <Input id="file" type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            {file && file.size > MAX_BYTES && <p role="alert" className="text-sm text-destructive">That file is larger than 200 MB.</p>}
          </TabsContent>
          <TabsContent value="text" className="space-y-1.5">
            <Label htmlFor="onlinetext">Your answer (plain text)</Label>
            <Textarea id="onlinetext" rows={8} value={text} onChange={(e) => setText(e.target.value)} />
          </TabsContent>
        </Tabs>
        <div className="flex gap-2">
          <Button variant="outline" disabled={!ready} onClick={() => open("draft")}>Save draft</Button>
          <Button disabled={!ready} onClick={() => open("final")}>Submit for grading</Button>
        </div>
      </CardContent>
      <Confirm
        open={intent !== null}
        onOpenChange={(next) => !next && setIntent(null)}
        title={intent === "final" ? "Submit for grading?" : "Save draft?"}
        description={
          intent === "final"
            ? "Your work is sent to SCELE and handed in. You may not be able to change it afterwards."
            : "Your work is sent to SCELE as a draft. It is not handed in yet."
        }
        confirmLabel={intent === "final" ? "Submit for grading" : "Save draft"}
        pending={submit.isPending}
        disabled={!data}
        onConfirm={() => submit.mutate(intent === "final")}
      >
        <div className="space-y-3 text-sm">
          <p className="rounded-lg bg-muted p-3 break-all">
            {kind === "file" ? `${file?.name} (${formatBytes(file?.size)})` : `${text.length} characters of online text`}
          </p>
          {preview.isError && <p role="alert" className="text-destructive">{preview.error.message}</p>}
          {!data && !preview.isError && <p role="status">Checking the assignment…</p>}
          {data && (
            <>
              <p>
                <strong>{data.assignment}</strong>
                {data.due && ` · due ${data.due} (${data.due_in})`}
              </p>
              {(data.overdue || data.past_cutoff) && (
                <Alert variant="destructive">
                  <TriangleAlert aria-hidden />
                  <AlertTitle>{data.past_cutoff ? "The cut-off date has passed" : "This is overdue"}</AlertTitle>
                  <AlertDescription>
                    {data.past_cutoff ? "SCELE may reject this submission." : "It will be marked as late."}
                  </AlertDescription>
                </Alert>
              )}
              {data.will_replace && (
                <p>
                  <strong>This replaces your current submission</strong>
                  {data.existing_files.length > 0 && `: ${data.existing_files.join(", ")}`}.
                </p>
              )}
            </>
          )}
          {submit.isError && <p role="alert" className="text-destructive">{submit.error.message}</p>}
        </div>
      </Confirm>
    </Card>
  );
}

function AssignmentView({ id }: { id: string }) {
  const query = useApi<{ info: AssignmentInfo; status: AssignmentStatus }>(`/assignments/${id}`);
  return (
    <Load query={query}>
      {({ info, status }) => (
        <div className="space-y-4">
          <PageHeader
            title={info.name}
            subtitle={<Link href={`/course/?id=${info.course_id}&tab=assignments`} className="hover:underline">Back to course</Link>}
            actions={info.due_in && <Badge variant="outline" className="text-sm">{info.due_in}</Badge>}
          />
          <Card>
            <CardContent className="space-y-3">
              <RichText html={info.instructions_html} fallback={info.instructions || "No instructions were provided."} />
              {info.attachments.map((file) => (
                <FileLink key={file.fileurl} url={file.fileurl} name={file.filename} size={file.filesize} />
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>
                <h2>Status</h2>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <dl className="grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-[10rem_1fr]">
                {Object.entries({
                  Due: info.due,
                  "Cut-off": info.cutoff,
                  "Maximum grade": info.grade,
                  ...status.fields,
                })
                  .filter(([key, value]) => value && key !== "Online text")
                  .map(([key, value]) => (
                    <div key={key} className="contents">
                      <dt className="text-muted-foreground">{key}</dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
              </dl>
              {status.onlinetext_html && (
                <div className="rounded-lg bg-muted p-3">
                  <RichText html={status.onlinetext_html} />
                </div>
              )}
              {status.files.map((file) => (
                <FileLink key={file.url} url={file.url} name={file.name} />
              ))}
            </CardContent>
          </Card>
          <Submission cmid={id} />
        </div>
      )}
    </Load>
  );
}

export default function AssignmentPage() {
  return <IdPage>{(id) => <AssignmentView id={id} />}</IdPage>;
}
