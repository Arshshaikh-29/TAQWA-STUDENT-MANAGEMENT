"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button, Skeleton } from "@/components/ui/primitives";
import {
  StudentAttendanceView,
  StudentResultsView,
} from "@/components/modules/StudentPersonalViews";
import { HomeworkModule } from "@/components/modules/HomeworkModule";

export default function ParentAcademicsPage() {
  const [children, setChildren] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [tab, setTab] = useState<"results" | "attendance" | "homework">("results");

  useEffect(() => {
    apiFetch<any[]>("/parents/my-children").then((list) => {
      setChildren(list);
      if (list[0]) setActiveId(list[0].student_id);
    });
  }, []);

  if (!activeId) return <Skeleton className="h-56 w-full" />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {children.map((c) => (
            <Button
              key={c.student_id}
              size="sm"
              variant={activeId === c.student_id ? "teal" : "outline"}
              onClick={() => setActiveId(c.student_id)}
            >
              {c.full_name}
            </Button>
          ))}
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={tab === "results" ? "primary" : "outline"} onClick={() => setTab("results")}>
            Marks &amp; Report Cards
          </Button>
          <Button size="sm" variant={tab === "attendance" ? "primary" : "outline"} onClick={() => setTab("attendance")}>
            Attendance
          </Button>
          <Button size="sm" variant={tab === "homework" ? "primary" : "outline"} onClick={() => setTab("homework")}>
            Homework
          </Button>
        </div>
      </div>

      {tab === "results" && <StudentResultsView studentId={activeId} />}
      {tab === "attendance" && <StudentAttendanceView studentId={activeId} />}
      {tab === "homework" && <HomeworkModule role="parent" studentId={activeId} />}
    </div>
  );
}
