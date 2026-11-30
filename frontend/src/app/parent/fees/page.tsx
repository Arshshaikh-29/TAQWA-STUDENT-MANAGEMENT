"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button, Skeleton } from "@/components/ui/primitives";
import { StudentFeesView } from "@/components/modules/StudentPersonalViews";

export default function ParentFeesPage() {
  const [children, setChildren] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);

  useEffect(() => {
    apiFetch<any[]>("/parents/my-children").then((list) => {
      setChildren(list);
      if (list[0]) setActiveId(list[0].student_id);
    });
  }, []);

  if (!activeId) return <Skeleton className="h-56 w-full" />;

  return (
    <div className="space-y-5">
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
      <StudentFeesView studentId={activeId} />
    </div>
  );
}
