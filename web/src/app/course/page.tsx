"use client";

import { Download, ExternalLink } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AliasButton } from "@/components/app/alias-button";
import { IdPage, Load, PageHeader, RichText, useApi } from "@/components/app/common";
import { Enrol } from "@/components/app/enrol";
import { GradeReport } from "@/components/app/grade-report";
import { OutlineSection } from "@/components/app/outline";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Activity, AssignmentInfo, CourseDetail, Person, Quiz, Resource, Section } from "@/lib/api";
import { fileHref, formatBytes, isWebUrl, sameOrigin } from "@/lib/links";
import { useMe } from "@/components/app/common";

const list = "divide-y overflow-hidden rounded-xl border bg-card";

function Contents({ id }: { id: string }) {
  const query = useApi<Section[]>(`/courses/${id}/contents`);
  return (
    <Load query={query} empty={{ title: "This course has no content yet" }}>
      {(sections) => (
        <div className="space-y-3">
          {sections.map((section, index) => (
            <OutlineSection key={index} section={section} courseId={id} />
          ))}
        </div>
      )}
    </Load>
  );
}

function Forums({ id }: { id: string }) {
  const query = useApi<Activity[]>(`/courses/${id}/forums`);
  return (
    <Load query={query} empty={{ title: "No forums" }}>
      {(forums) => (
        <ul className={list}>
          {forums.map((forum) => (
            <li key={forum.cmid}>
              <Link href={`/forum/?id=${forum.cmid}&course=${id}`} className="block px-4 py-3 text-sm font-medium hover:bg-muted">
                {forum.name}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function Assignments({ id }: { id: string }) {
  const query = useApi<AssignmentInfo[]>(`/courses/${id}/assignments`);
  return (
    <Load query={query} empty={{ title: "No assignments" }}>
      {(items) => (
        <ul className={list}>
          {items.map((item) => (
            <li key={item.cmid}>
              <Link href={`/assignment/?id=${item.cmid}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted">
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">{item.name}</span>
                  <span className="block text-xs text-muted-foreground">{item.due ? `Due ${item.due}` : "No due date"}</span>
                </span>
                {item.due_in && <Badge variant="outline">{item.due_in}</Badge>}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function Resources({ id }: { id: string }) {
  const base = useMe().data?.base_url ?? "";
  const query = useApi<Resource[]>(`/courses/${id}/resources`);
  return (
    <Load query={query} empty={{ title: "No files or links" }}>
      {(items) => (
        <ul className={list}>
          {items.map((item, index) => {
            const hosted = sameOrigin(item.fileurl, base) && item.fileurl.includes("/pluginfile.php/");
            const href = hosted ? fileHref(item.fileurl) : isWebUrl(item.fileurl) ? item.fileurl : "";
            const Icon = hosted ? Download : ExternalLink;
            return (
              <li key={`${item.cmid}-${index}`} className="flex items-center gap-3 px-4 py-3">
                <span className="min-w-0 flex-1">
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer" className="text-sm font-medium break-words hover:underline">
                      {item.filename || item.name}
                    </a>
                  ) : (
                    <span className="text-sm font-medium">{item.name}</span>
                  )}
                  <span className="block text-xs text-muted-foreground">
                    {[item.section, item.name !== item.filename && item.name, formatBytes(item.filesize)].filter(Boolean).join(" · ")}
                  </span>
                </span>
                {href && <Icon className="size-4 text-muted-foreground" aria-hidden />}
              </li>
            );
          })}
        </ul>
      )}
    </Load>
  );
}

function Quizzes({ id }: { id: string }) {
  const base = useMe().data?.base_url ?? "";
  const query = useApi<Quiz[]>(`/courses/${id}/quizzes`);
  return (
    <Load query={query} empty={{ title: "No quizzes" }}>
      {(items) => (
        <ul className={list}>
          {items.map((quiz) => (
            <li key={quiz.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <span className="min-w-0 flex-1">
                <a href={`${base}/mod/quiz/view.php?id=${quiz.cmid}`} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-sm font-medium hover:underline">
                  {quiz.name} <ExternalLink className="size-3.5" aria-label="opens on SCELE" />
                </a>
                <span className="block text-xs text-muted-foreground">
                  {[quiz.closes && `Closes ${quiz.closes}`, quiz.time_limit, `Attempts ${quiz.attempts_used ?? "?"}${quiz.attempts_allowed ? ` of ${quiz.attempts_allowed}` : ""}`].filter(Boolean).join(" · ")}
                </span>
              </span>
              {quiz.best_grade && <Badge variant="secondary">Best {quiz.best_grade}</Badge>}
              <Badge variant="outline">{quiz.status}</Badge>
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function People({ id }: { id: string }) {
  const query = useApi<Person[]>(`/courses/${id}/people`);
  return (
    <Load query={query} empty={{ title: "No people visible" }}>
      {(people) => (
        <ul className={list}>
          {people.map((person) => (
            <li key={person.id} className="flex flex-wrap items-center gap-2 px-4 py-2.5">
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-medium">{person.name}</span>
                <span className="block text-xs text-muted-foreground">{[person.email, ...person.groups].filter(Boolean).join(" · ")}</span>
              </span>
              {person.roles.map((role) => (
                <Badge key={role} variant="outline">{role}</Badge>
              ))}
            </li>
          ))}
        </ul>
      )}
    </Load>
  );
}

function Info({ course }: { course: CourseDetail }) {
  const facts = [
    ["Category", course.category],
    ["Starts", course.start],
    ["Ends", course.end],
    ["Teachers", course.teachers.map((t) => t.name).join(", ")],
  ].filter(([, value]) => value);
  return (
    <div className="space-y-4 rounded-xl border bg-card p-4">
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[8rem_1fr]">
        {facts.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-muted-foreground">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <RichText html={course.summary_html} fallback={course.summary} />
    </div>
  );
}

const TABS = ["contents", "forums", "assignments", "resources", "quizzes", "grades", "people", "info"];

function CourseView({ id, tab }: { id: string; tab: string }) {
  const router = useRouter();
  const query = useApi<CourseDetail>(`/courses/${id}`);
  return (
    <Load query={query}>
      {(course) => (
        <>
          <PageHeader
            title={course.fullname}
            subtitle={[course.shortname, course.teachers[0]?.name].filter(Boolean).join(" · ")}
            actions={course.enrolled ? <AliasButton courseId={id} /> : <Enrol courseId={id} name={course.fullname} />}
          />
          {course.enrolled ? (
            <Tabs value={TABS.includes(tab) ? tab : "contents"} onValueChange={(value) => router.replace(`/course/?id=${id}&tab=${value}`, { scroll: false })} className="gap-4">
              <div className="overflow-x-auto pb-1.5">
                <TabsList variant="line">
                  {TABS.map((name) => (
                    <TabsTrigger key={name} value={name} className="capitalize">{name}</TabsTrigger>
                  ))}
                </TabsList>
              </div>
              <TabsContent value="contents"><Contents id={id} /></TabsContent>
              <TabsContent value="forums"><Forums id={id} /></TabsContent>
              <TabsContent value="assignments"><Assignments id={id} /></TabsContent>
              <TabsContent value="resources"><Resources id={id} /></TabsContent>
              <TabsContent value="quizzes"><Quizzes id={id} /></TabsContent>
              <TabsContent value="grades"><GradeReport courseId={id} /></TabsContent>
              <TabsContent value="people"><People id={id} /></TabsContent>
              <TabsContent value="info"><Info course={course} /></TabsContent>
            </Tabs>
          ) : (
            <Info course={course} />
          )}
        </>
      )}
    </Load>
  );
}

export default function CoursePage() {
  return <IdPage>{(id, params) => <CourseView id={id} tab={params.get("tab") ?? "contents"} />}</IdPage>;
}
