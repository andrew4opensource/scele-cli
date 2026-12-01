"use client";

import { useState } from "react";
import { Load, PageHeader, useCourses } from "@/components/app/common";
import { GradeReport } from "@/components/app/grade-report";
import { Button } from "@/components/ui/button";

export default function GradesPage() {
  const courses = useCourses();
  const [chosen, setChosen] = useState("");
  return (
    <>
      <PageHeader title="Grades" subtitle="Pick a course." />
      <Load query={courses} empty={{ title: "No courses yet" }}>
        {(list) => {
          const current = chosen || list[0].id;
          return (
            <div className="space-y-5">
              <div role="group" aria-label="Course" className="flex flex-wrap gap-2">
                {list.map((course) => (
                  <Button key={course.id} variant={course.id === current ? "default" : "outline"} aria-pressed={course.id === current} title={course.name} onClick={() => setChosen(course.id)}>
                    {course.shortname || course.name}
                  </Button>
                ))}
              </div>
              <GradeReport key={current} courseId={current} />
            </div>
          );
        }}
      </Load>
    </>
  );
}
