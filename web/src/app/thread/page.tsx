"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Reply } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Enter, IdPage, Load, PageHeader, RichText, useApi } from "@/components/app/common";
import { Confirm } from "@/components/app/confirm";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { send, type Post } from "@/lib/api";

function PostCard({ post, threadId }: { post: Post; threadId: string }) {
  const client = useQueryClient();
  const [writing, setWriting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState("");
  const reply = useMutation({
    mutationFn: () =>
      send("POST", `/posts/${post.id}/replies`, {
        message,
        subject: post.subject.startsWith("Re:") ? post.subject : `Re: ${post.subject}`,
      }),
    onSuccess: () => {
      setConfirming(false);
      setWriting(false);
      setMessage("");
      toast.success("Reply posted");
      client.invalidateQueries({ queryKey: [`/threads/${threadId}`] });
    },
  });
  return (
    <article className="rounded-xl border bg-card p-4" style={{ marginLeft: `${Math.min(post.depth, 5) * 1.5}rem` }}>
      <header className="mb-2">
        <h2 className="text-sm font-semibold">{post.subject}</h2>
        <p className="text-xs text-muted-foreground">{post.author} · {post.created}</p>
      </header>
      <RichText html={post.body_html} fallback={post.body} />
      <div className="mt-3">
        {writing ? (
          <Enter>
            <div className="space-y-2">
              <Label htmlFor={`reply-${post.id}`}>Your reply to {post.author}</Label>
              <Textarea id={`reply-${post.id}`} rows={5} autoFocus value={message} onChange={(e) => setMessage(e.target.value)} />
              <div className="flex gap-2">
                <Button disabled={!message.trim()} onClick={() => { reply.reset(); setConfirming(true); }}>Review reply</Button>
                <Button variant="ghost" onClick={() => setWriting(false)}>Cancel</Button>
              </div>
            </div>
          </Enter>
        ) : (
          <Button variant="ghost" size="sm" onClick={() => setWriting(true)}>
            <Reply aria-hidden /> Reply
          </Button>
        )}
      </div>
      <Confirm
        open={confirming}
        onOpenChange={setConfirming}
        title="Post this reply?"
        description={`It will be posted on SCELE as a reply to ${post.author}.`}
        confirmLabel="Post reply"
        pending={reply.isPending}
        onConfirm={() => reply.mutate()}
      >
        <p className="max-h-60 overflow-y-auto rounded-lg bg-muted p-3 text-sm whitespace-pre-wrap">{message}</p>
        {reply.isError && <p role="alert" className="text-sm text-destructive">{reply.error.message}</p>}
      </Confirm>
    </article>
  );
}

function ThreadView({ id }: { id: string }) {
  const query = useApi<Post[]>(`/threads/${id}`);
  return (
    <>
      <PageHeader title={query.data?.[0]?.subject ?? "Discussion"} />
      <Load query={query} empty={{ title: "No posts" }}>
        {(posts) => (
          <div className="space-y-3">
            {posts.map((post) => (
              <PostCard key={post.id} post={post} threadId={id} />
            ))}
          </div>
        )}
      </Load>
    </>
  );
}

export default function ThreadPage() {
  return <IdPage>{(id) => <ThreadView id={id} />}</IdPage>;
}
