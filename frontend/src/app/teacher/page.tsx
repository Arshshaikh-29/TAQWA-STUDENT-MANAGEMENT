"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  Calendar,
  Clock,
  GraduationCap,
  Layers,
  MapPin,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Skeleton,
  StatCard,
  useToast,
} from "@/components/ui/primitives";

export default function TeacherDashboardPage() {
  const { toast } = useToast();
  const [data, setData] = useState<any>(null);

  const load = useCallback(() => {
    apiFetch("/analytics/teacher/dashboard").then(setData).catch(() => {});
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!data) {
    return (
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-28 w-full" />)}
      </div>
    );
  }

  const k = data.kpis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Welcome, {data.teacher.full_name}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {data.teacher.employee_code} • {data.teacher.specialization}
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/teacher/attendance">
            <Button variant="teal" size="sm">
              <MapPin className="h-4 w-4" />
              {k.checked_in_today ? "Attendance & GPS" : "Mark GPS Check-In"}
            </Button>
          </Link>
          <Link href="/teacher/exams">
            <Button variant="primary" size="sm">Enter Test Marks</Button>
          </Link>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Assigned Classes"
          value={k.assigned_classes}
          subtext={`${k.assigned_subjects} assigned subject(s)`}
          icon={<Layers className="h-5 w-5" />}
          accent="navy"
        />
        <StatCard
          label="Assigned Students"
          value={k.total_students}
          subtext="Scoped strictly to your batches"
          icon={<GraduationCap className="h-5 w-5" />}
          accent="teal"
        />
        <StatCard
          label="Today's Lectures"
          value={k.today_lectures}
          subtext={`Homework posted: ${k.homework_posted}`}
          icon={<Calendar className="h-5 w-5" />}
          accent="slate"
        />
        <StatCard
          label="GPS Check-In Today"
          value={k.checked_in_today ? (k.geofence_verified_today ? "Verified" : "Recorded") : "Pending"}
          subtext="Mumbra Campus Geofence"
          icon={<MapPin className="h-5 w-5" />}
          accent="teal"
        />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Clock className="h-5 w-5 text-tealbrand-600" />
              Today&apos;s Teaching Schedule
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.today_schedule.length === 0 ? (
              <p className="text-sm text-slate-500">No lectures scheduled for today.</p>
            ) : (
              data.today_schedule.map((l: any) => (
                <div
                  key={l.id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 text-sm"
                >
                  <div>
                    <p className="font-semibold text-navy-900 dark:text-white">{l.subject_name}</p>
                    <p className="text-xs text-slate-500">{l.class_name} • {l.room}</p>
                  </div>
                  <Badge variant="teal">
                    {l.start_time} – {l.end_time}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-tealbrand-600" />
              Chapter Completion Progress
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.syllabus_progress.map((s: any) => (
              <div
                key={s.subject_id}
                className="rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 space-y-2 text-xs"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-sm text-navy-900 dark:text-white">{s.subject_name}</p>
                    <p className="text-slate-500">{s.class_name}</p>
                  </div>
                  <Badge variant="navy">{s.percent}%</Badge>
                </div>
                <div className="h-2 rounded-full bg-slate-200 dark:bg-navy-800 overflow-hidden">
                  <div className="h-full bg-tealbrand-600 rounded-full" style={{ width: `${s.percent}%` }} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">
                    {s.completed_chapters} / {s.total_chapters} chapters completed
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-7 px-2.5"
                    disabled={s.completed_chapters >= s.total_chapters}
                    onClick={async () => {
                      await apiFetch(`/academics/subjects/${s.subject_id}/chapters`, {
                        method: "PATCH",
                        body: JSON.stringify({ completed_chapters: s.completed_chapters + 1 }),
                      });
                      toast("Chapter completion updated.");
                      load();
                    }}
                  >
                    +1 Completed
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
