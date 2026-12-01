export type Me = {
  authenticated: boolean;
  profile: string;
  base_url: string;
  version: string;
  user?: string;
  username?: string;
};
export type Course = { id: string; name: string; url: string; category: string; shortname: string; progress: number | null };
export type CourseDetail = {
  id: string; shortname: string; fullname: string; category: string; summary: string; summary_html: string;
  start: string; end: string; teachers: { id: string; name: string }[]; enrolled: boolean;
};
export type Category = { id: string; name: string; url: string; course_count: number | null };
export type Activity = { cmid: string; type: string; name: string; url: string; section: string };
export type Section = { name: string; summary: string; summary_html: string; activities: Activity[] };
export type Resource = {
  cmid: string; name: string; type: string; fileurl: string; filename: string; filesize: number | null;
  section: string; modified: number | null; filepath: string;
};
export type Discussion = {
  id: string; name: string; url: string; author: string; replies: number | null;
  last_post: string; created: string; unread: number | null;
};
export type Post = {
  id: string; author: string; created: string; subject: string; body: string; body_html: string;
  parent: string; depth: number;
};
export type AssignmentInfo = {
  id: string; cmid: string; course_id: string; name: string; due: string; due_in: string; cutoff: string;
  allow_late: boolean; grade: string; instructions: string; instructions_html: string;
  team_submission: boolean; max_attempts: number | null;
  attachments: { filename: string; filesize: number; fileurl: string }[];
};
export type AssignmentStatus = {
  cmid: string; name: string; fields: Record<string, string>;
  files: { name: string; url: string }[]; onlinetext_html: string;
};
export type SubmitPreview = {
  assignment: string; due: string; due_in: string; overdue: boolean; past_cutoff: boolean; allow_late: boolean;
  existing_status: string; existing_files: string[]; will_replace: boolean;
};
export type Announcement = { subject: string; author: string; date: string; body: string; body_html: string; permalink: string };
export type Grade = {
  item: string; type: string; grade: string; range: string; percentage: string;
  feedback: string; feedback_html: string; weight: string; graded: string;
};
export type GradeSummary = {
  items_graded: number; items_total: number; weight_graded: number; weight_total: number;
  current_percent: number | null; max_possible_percent: number | null; target: number | null;
  needed_percent_on_remaining: number | null; achievable: boolean | null; note: string;
};
export type Person = { id: string; name: string; roles: string[]; email: string; groups: string[] };
export type Quiz = {
  id: string; cmid: string; name: string; status: string; opens: string; closes: string; closes_in: string;
  time_limit: string; attempts_allowed: number | null; attempts_used: number | null; best_grade: string;
};
export type Deadline = { name: string; course: string; course_id: string; when: string; due_in: string; type: string; url: string };
export type Digest = {
  deadlines: Deadline[];
  pending: { name: string; cmid: string; status: string }[];
};
export type CalendarEvent = { id: string; name: string; when: string; type: string; course_id: string; description: string };
export type Notification = {
  id: string; subject: string; sender: string; time: string; text: string; text_html: string; read: boolean;
};
export type Change = { kind: string; course: string; name: string; detail: string; url: string };
export type SearchHit = { kind: string; course: string; name: string; snippet: string; id: string; url: string };
export type Aliases = Record<string, string>;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      credentials: "same-origin",
      headers: { "X-Scele-UI": "1", ...init.headers },
    });
  } catch {
    throw new ApiError(0, "offline", "The scele UI server is not responding. Run `scele ui` again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401) window.dispatchEvent(new Event("scele:unauthenticated"));
    throw new ApiError(res.status, data?.error ?? "request_failed", data?.message ?? `Request failed (${res.status})`);
  }
  return data as T;
}

export function send<T>(method: "POST" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
  return api<T>(path, {
    method,
    ...(body === undefined ? {} : { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } }),
  });
}

export function uploadFile<T>(path: string, file: File): Promise<T> {
  return api<T>(path, {
    method: "POST",
    body: file,
    headers: { "Content-Type": "application/octet-stream", "X-Filename": encodeURIComponent(file.name) },
  });
}
