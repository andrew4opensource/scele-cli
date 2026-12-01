"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { IdPage, Load, PageHeader, useApi } from "@/components/app/common";
import { Confirm } from "@/components/app/confirm";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { send, type Activity, type Discussion } from "@/lib/api";

function NewDiscussion({ forumId, title }: { forumId: string; title: string }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const post = useMutation({
    mutationFn: () => send("POST", `/forums/${forumId}/discussions`, { subject, message }),
    onSuccess: () => {
      setOpen(false);
      setSubject("");
      setMessage("");
      toast.success("Discussion posted");
      client.invalidateQueries({ queryKey: [`/forums/${forumId}`] });
    },
  });
  return (
    <>
      <Button onClick={() => { post.reset(); setOpen(true); }}>
        <Plus aria-hidden /> New discussion
      </Button>
      <Confirm
        open={open}
        onOpenChange={setOpen}
        title="New discussion"
        description={`This will be posted to ${title} on SCELE, visible to others in the course.`}
        confirmLabel="Post discussion"
        pending={post.isPending}
        disabled={!subject.trim() || !message.trim()}
        onConfirm={() => post.mutate()}
      >
        <div className="space-y-1.5">
          <Label htmlFor="subject">Subject</Label>
          <Input id="subject" value={subject} maxLength={255} onChange={(e) => setSubject(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="message">Message</Label>
          <Textarea id="message" rows={7} value={message} onChange={(e) => setMessage(e.target.value)} />
        </div>
        {post.isError && <p role="alert" className="text-sm text-destructive">{post.error.message}</p>}
      </Confirm>
    </>
  );
}

function ForumView({ id, course }: { id: string; course: string }) {
  const query = useApi<Discussion[]>(`/forums/${id}`);
  const forums = useApi<Activity[]>(`/courses/${course}/forums`, /^\d+$/.test(course));
  const title = forums.data?.find((f) => f.cmid === id)?.name ?? "Forum";
  const subscribe = useMutation({
    mutationFn: (subscribed: boolean) => send<{ subscribed: boolean }>("POST", `/forums/${id}/subscription`, { subscribed }),
    onSuccess: ({ subscribed }) => toast.success(subscribed ? "Subscribed to this forum" : "Unsubscribed from this forum"),
    onError: (error) => toast.error(error.message),
  });
  return (
    <>
      <PageHeader
        title={title}
        subtitle={course ? <Link href={`/course/?id=${course}`} className="hover:underline">Back to course</Link> : undefined}
        actions={
          <>
            <Button variant="outline" disabled={subscribe.isPending} onClick={() => subscribe.mutate(true)}>
              <Bell aria-hidden /> Subscribe
            </Button>
            <Button variant="ghost" disabled={subscribe.isPending} onClick={() => subscribe.mutate(false)}>
              <BellOff aria-hidden /> Unsubscribe
            </Button>
            <NewDiscussion forumId={id} title={title} />
          </>
        }
      />
      <Load query={query} empty={{ title: "No discussions yet", hint: "Some forums stay empty until someone posts." }}>
        {(discussions) => (
          <ul className="divide-y overflow-hidden rounded-xl border bg-card">
            {discussions.map((item) => (
              <li key={item.id}>
                <Link href={`/thread/?id=${item.id}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted">
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium">{item.name}</span>
                    <span className="block text-xs text-muted-foreground">{item.author} · last post {item.last_post}</span>
                  </span>
                  {!!item.unread && <Badge>{item.unread} unread</Badge>}
                  <Badge variant="outline">{item.replies ?? 0} replies</Badge>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Load>
    </>
  );
}

export default function ForumPage() {
  return <IdPage>{(id, params) => <ForumView id={id} course={params.get("course") ?? ""} />}</IdPage>;
}
