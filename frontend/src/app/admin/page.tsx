"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Award,
  BookOpen,
  CalendarCheck,
  GraduationCap,
  IndianRupee,
  UserCheck,
  UserPlus,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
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
} from "@/components/ui/primitives";
import { formatINR } from "@/lib/utils";

export default function AdminDashboardPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/analytics/admin/dashboard")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return (
      <div className="space-y-4">
        <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  const k = data.kpis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Taqwa Education Hub — Executive Overview
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time academic, attendance, financial, and mentoring intelligence for Mumbra campus.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/admin/students">
            <Button variant="primary" size="sm">Manage Students</Button>
          </Link>
          <Link href="/admin/examinations">
            <Button variant="teal" size="sm">Generate Report Cards</Button>
          </Link>
        </div>
      </div>

      {/* Clean Database Quick Start Checklist */}
      {k.total_students === 0 && k.total_classes === 0 && (
        <Card className="border-tealbrand-300 dark:border-tealbrand-700 bg-tealbrand-50/50 dark:bg-navy-900/70">
          <CardHeader>
            <CardTitle>Welcome to Taqwa Education Hub — Admin First-Time Setup</CardTitle>
            <Badge variant="teal">Clean Database • No Dummy Records</Badge>
          </CardHeader>
          <CardContent className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <Link href="/admin/academics" className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] p-4 hover:border-tealbrand-500 transition-colors">
              <p className="font-bold text-navy-900 dark:text-white">1. Classes, Batches &amp; Subjects</p>
              <p className="text-slate-500 mt-1">Create Std 5th–12th (MSB, CBSE, ICSE), batches &amp; subjects.</p>
            </Link>
            <Link href="/admin/teachers" className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] p-4 hover:border-tealbrand-500 transition-colors">
              <p className="font-bold text-navy-900 dark:text-white">2. Add Faculty (with Gmail)</p>
              <p className="text-slate-500 mt-1">Create teacher accounts &amp; assign their subjects/classes.</p>
            </Link>
            <Link href="/admin/students" className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] p-4 hover:border-tealbrand-500 transition-colors">
              <p className="font-bold text-navy-900 dark:text-white">3. Register Real Students</p>
              <p className="text-slate-500 mt-1">Admit students individually or bulk-import via CSV.</p>
            </Link>
            <Link href="/admin/settings" className="rounded-xl border border-slate-200 dark:border-navy-700 bg-white dark:bg-[#0D1E36] p-4 hover:border-tealbrand-500 transition-colors">
              <p className="font-bold text-navy-900 dark:text-white">4. Bind Gmail for Google Login</p>
              <p className="text-slate-500 mt-1">Bind your Gmail under Accounts &amp; configure institute settings.</p>
            </Link>
          </CardContent>
        </Card>
      )}

      {/* KPI Grid */}
      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Active Students"
          value={k.total_students}
          subtext={`Across ${k.total_classes} active classes`}
          icon={<GraduationCap className="h-5 w-5" />}
          accent="navy"
        />
        <StatCard
          label="Overall Attendance"
          value={`${k.overall_attendance_percent}%`}
          subtext={`Faculty: ${k.total_teachers} active teachers`}
          icon={<CalendarCheck className="h-5 w-5" />}
          accent="teal"
        />
        <StatCard
          label="Fees Collected"
          value={formatINR(k.total_fees_collected)}
          subtext={`Pending Dues: ${formatINR(k.total_fees_pending)}`}
          icon={<IndianRupee className="h-5 w-5" />}
          accent="teal"
        />
        <StatCard
          label="Open Enquiries / Syllabus"
          value={`${k.open_enquiries} Leads`}
          subtext={`Avg Syllabus: ${k.avg_chapter_completion_percent}% complete`}
          icon={<UserPlus className="h-5 w-5" />}
          accent="slate"
        />
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>Daily Attendance Trend (%)</CardTitle>
            <Badge variant="teal">Last 14 Recorded Days</Badge>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.attendance_trend}>
                <defs>
                  <linearGradient id="attFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#0D9488" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#0D9488" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="percentage"
                  name="Attendance %"
                  stroke="#0D9488"
                  strokeWidth={2.5}
                  fill="url(#attFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Fee Collections vs Expenses</CardTitle>
            <Badge variant="navy">INR</Badge>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.finance_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="collected" name="Collected" fill="#0D9488" radius={[5, 5, 0, 0]} />
                <Bar dataKey="expenses" name="Expenses" fill="#0F2544" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Bottom Insights Row */}
      <div className="grid lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Award className="h-5 w-5 text-tealbrand-600" />
              Top Academic Performers
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {data.top_performers.map((p: any, i: number) => (
              <div
                key={p.student_id}
                className="flex items-center justify-between rounded-xl border border-slate-100 dark:border-navy-800 px-4 py-3 text-sm"
              >
                <div className="flex items-center gap-3">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-navy-800 text-white text-xs font-bold">
                    {i + 1}
                  </span>
                  <div>
                    <p className="font-semibold text-navy-900 dark:text-white">{p.student_name}</p>
                    <p className="text-xs text-slate-500">
                      {p.student_code} • Attendance: {p.attendance_percent}%
                    </p>
                  </div>
                </div>
                <Badge variant="teal">{p.overall_exam_percent}% avg</Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-5 w-5 text-navy-700 dark:text-tealbrand-400" />
              Students Recommended for Mentoring (RCA)
            </CardTitle>
            <Link href="/admin/rca">
              <Button size="sm" variant="outline">Open RCA</Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {data.students_needing_support.length === 0 ? (
              <p className="text-sm text-slate-500">All tracked students are currently On Track.</p>
            ) : (
              data.students_needing_support.map((s: any) => (
                <div
                  key={s.student_id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 dark:border-navy-800 px-4 py-3 text-sm"
                >
                  <div>
                    <p className="font-semibold text-navy-900 dark:text-white">{s.student_name}</p>
                    <p className="text-xs text-slate-500">
                      Attendance: {s.attendance_percent}% • Exam Avg: {s.overall_exam_percent ?? "N/A"}%
                    </p>
                  </div>
                  <Badge variant={s.support_priority === "High Support Priority" ? "danger" : "navy"}>
                    {s.support_priority}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
