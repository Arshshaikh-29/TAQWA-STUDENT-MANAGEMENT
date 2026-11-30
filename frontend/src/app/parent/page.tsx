"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button, Card, EmptyState, Skeleton } from "@/components/ui/primitives";
import { StudentOverviewPanel } from "@/components/modules/StudentPersonalViews";

export default function ParentOverviewPage() {
  const [children, setChildren] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<any[]>("/parents/my-children")
      .then((list) => {
        setChildren(list);
        if (list[0]) setActiveId(list[0].student_id);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Skeleton className="h-64 w-full" />;
  if (children.length === 0) {
    return (
      <Card className="p-6">
        <EmptyState
          title="No linked students"
          description="Contact Taqwa Education Hub administration (9004698510) to link your child's profile."
        />
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Parent Portal — Linked Children
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Select a linked ward below to view real-time attendance, exam performance, remarks &amp; fees.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {children.map((c) => (
            <Button
              key={c.student_id}
              size="sm"
              variant={activeId === c.student_id ? "teal" : "outline"}
              onClick={() => setActiveId(c.student_id)}
            >
              {c.full_name} ({c.class_name})
            </Button>
          ))}
        </div>
      </div>

      {activeId && <StudentOverviewPanel studentId={activeId} />}
    </div>
  );
}
