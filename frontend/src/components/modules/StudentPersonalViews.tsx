"use client";

import React, { useEffect, useState } from "react";
import {
  Award,
  BookOpen,
  CalendarCheck,
  Download,
  FileText,
  IndianRupee,
  MessageSquare,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiDownload, apiFetch } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  Skeleton,
  StatCard,
} from "@/components/ui/primitives";
import { formatDate, formatINR } from "@/lib/utils";

export function StudentOverviewPanel({ studentId }: { studentId: number }) {
  const [overview, setOverview] = useState<any>(null);
  const [remarks, setRemarks] = useState<any[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch(`/analytics/student/${studentId}/overview`),
      apiFetch<any[]>(`/engagement/remarks/student/${studentId}`),
    ])
      .then(([ov, rem]) => {
        setOverview(ov);
        setRemarks(rem);
      })
      .catch(() => {});
  }, [studentId]);

  if (!overview) {
    return (
      <div className="space-y-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-28 w-full" />)}
        </div>
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const m = overview.measured_metrics;
  const subjectData = Object.entries(m.subject_averages || {}).map(([name, avg]) => ({
    subject: name,
    percentage: Number(avg),
  }));

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-r from-navy-900 to-navy-800 text-white p-5 sm:p-6 flex flex-wrap items-center justify-between gap-4 shadow-md">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-tealbrand-300">
            {overview.student.student_code} • {overview.student.board}
          </p>
          <h2 className="text-2xl font-bold mt-1">{overview.student.full_name}</h2>
          <p className="text-sm text-slate-300 mt-0.5">
            {overview.student.class_name} • Guardian: {overview.student.guardian_name}
          </p>
        </div>
        <Badge variant="teal" className="text-xs py-1 px-3">
          Academic Status: {overview.support_priority}
        </Badge>
      </div>

      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Attendance"
          value={`${m.attendance_percent}%`}
          subtext={`${m.absent_days} absent day(s) recorded`}
          icon={<CalendarCheck className="h-5 w-5" />}
          accent="teal"
        />
        <StatCard
          label="Exam Average"
          value={m.overall_exam_percent !== null ? `${m.overall_exam_percent}%` : "—"}
          subtext={`Trend: ${m.exam_trend}`}
          icon={<Award className="h-5 w-5" />}
          accent="navy"
        />
        <StatCard
          label="Homework Completed"
          value={`${m.homework_completion_percent}%`}
          subtext={`${m.homework_completed} / ${m.homework_assigned} submitted`}
          icon={<BookOpen className="h-5 w-5" />}
          accent="slate"
        />
        <StatCard
          label="Fee Balance Due"
          value={formatINR(overview.fee_summary.balance_due)}
          subtext={`Paid: ${formatINR(overview.fee_summary.total_paid)}`}
          icon={<IndianRupee className="h-5 w-5" />}
          accent="navy"
        />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <CardTitle>Subject-Wise Performance (%)</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            {subjectData.length === 0 ? (
              <EmptyState title="No exam marks yet" description="Subject scores will chart here once published." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={subjectData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="subject" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="percentage" name="Score %" fill="#0D9488" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Examination Improvement Trend</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            {(m.exam_series || []).length === 0 ? (
              <EmptyState title="No exam trend yet" description="Multi-exam comparison charts appear automatically." />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={m.exam_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="exam_name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="percentage"
                    name="Overall %"
                    stroke="#0F2544"
                    strokeWidth={3}
                    dot={{ r: 5, fill: "#0D9488" }}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <MessageSquare className="h-5 w-5 text-tealbrand-600" />
            Teacher Remarks &amp; Feedback
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {remarks.length === 0 ? (
            <p className="text-xs text-slate-500">No teacher remarks recorded yet.</p>
          ) : (
            remarks.map((r) => (
              <div key={r.id} className="rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 text-sm">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <Badge variant="teal">{r.category}</Badge>
                  <span className="text-xs text-slate-400">
                    {r.author_name} • {formatDate(r.created_at)}
                  </span>
                </div>
                <p className="text-slate-700 dark:text-slate-200 text-xs leading-relaxed">{r.remark}</p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function StudentAttendanceView({ studentId }: { studentId: number }) {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiFetch(`/attendance/student/${studentId}`).then(setData).catch(() => {});
  }, [studentId]);

  if (!data) return <Skeleton className="h-56 w-full" />;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <StatCard label="Percentage" value={`${data.summary.percentage}%`} icon={<CalendarCheck className="h-4 w-4" />} accent="teal" />
        <StatCard label="Present" value={data.summary.present} icon={<CalendarCheck className="h-4 w-4" />} accent="navy" />
        <StatCard label="Absent" value={data.summary.absent} icon={<CalendarCheck className="h-4 w-4" />} accent="slate" />
        <StatCard label="Late" value={data.summary.late} icon={<CalendarCheck className="h-4 w-4" />} accent="slate" />
        <StatCard label="Leave" value={data.summary.leave} icon={<CalendarCheck className="h-4 w-4" />} accent="slate" />
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Date-Wise Attendance Log (Read-Only)</CardTitle>
        </CardHeader>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Remarks</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
              {data.records.map((r: any) => (
                <tr key={r.id}>
                  <td className="py-3 px-4 font-medium">{formatDate(r.date)}</td>
                  <td className="py-3 px-4">
                    <Badge variant={r.status === "Present" ? "teal" : r.status === "Absent" ? "danger" : "navy"}>
                      {r.status}
                    </Badge>
                  </td>
                  <td className="py-3 px-4 text-xs text-slate-500">{r.remarks || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}

export function StudentResultsView({ studentId }: { studentId: number }) {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    apiFetch(`/examinations/student/${studentId}/results`).then(setData).catch(() => {});
  }, [studentId]);

  if (!data) return <Skeleton className="h-56 w-full" />;

  return (
    <div className="space-y-5">
      {data.results.length === 0 ? (
        <Card className="p-6">
          <EmptyState title="No published results yet" description="Examination report cards will appear here once published." />
        </Card>
      ) : (
        data.results.map((ex: any) => (
          <Card key={ex.exam_id}>
            <CardHeader>
              <div>
                <CardTitle>{ex.exam_name}</CardTitle>
                <p className="text-xs text-slate-500 mt-0.5">
                  {ex.category} • {formatDate(ex.start_date)} • Rank #{ex.rank} of {ex.class_strength}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="teal">{ex.percentage}% • {ex.grade}</Badge>
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() =>
                    apiDownload(
                      `/examinations/${ex.exam_id}/report-card/${studentId}/pdf?board_template=${ex.board_template}`,
                      `ReportCard_${ex.exam_name.replace(/\s+/g, "_")}.pdf`
                    )
                  }
                >
                  <FileText className="h-3.5 w-3.5" /> Download PDF Report Card
                </Button>
              </div>
            </CardHeader>
            <CardContent className="p-0 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                    <th className="py-2.5 px-4">Subject</th>
                    <th className="py-2.5 px-4">Marks</th>
                    <th className="py-2.5 px-4">Percentage</th>
                    <th className="py-2.5 px-4">Grade</th>
                    <th className="py-2.5 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {ex.subjects.map((s: any) => (
                    <tr key={s.subject_id}>
                      <td className="py-2.5 px-4 font-medium">{s.subject_name}</td>
                      <td className="py-2.5 px-4">
                        {s.is_absent ? "AB" : `${s.marks_obtained} / ${s.max_marks}`}
                      </td>
                      <td className="py-2.5 px-4">{s.percentage}%</td>
                      <td className="py-2.5 px-4">{s.grade}</td>
                      <td className="py-2.5 px-4">
                        <Badge variant={s.status === "PASS" ? "teal" : "danger"}>{s.status}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        ))
      )}
    </div>
  );
}

export function StudentFeesView({ studentId }: { studentId: number }) {
  const [fees, setFees] = useState<any[]>([]);
  useEffect(() => {
    apiFetch<any[]>(`/finance/fees?student_id=${studentId}`).then(setFees).catch(() => {});
  }, [studentId]);

  if (fees.length === 0) {
    return (
      <Card className="p-6">
        <EmptyState title="No fee ledger found" description="Fee plans and payment receipts will appear here." />
      </Card>
    );
  }

  return (
    <div className="space-y-5">
      {fees.map((f) => (
        <Card key={f.id}>
          <CardHeader>
            <div>
              <CardTitle>Fee Account — {f.billing_plan} Plan</CardTitle>
              <p className="text-xs text-slate-500">
                Tuition: {formatINR(f.tuition_fee)} • Net Payable: {formatINR(f.net_payable)} • Balance: {formatINR(f.balance_due)}
              </p>
            </div>
            <Badge variant={f.status === "Paid" ? "teal" : f.status === "Overdue" ? "danger" : "navy"}>
              {f.status}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {f.payments.map((p: any) => (
              <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-navy-700 p-3 text-sm">
                <div>
                  <p className="font-semibold text-navy-900 dark:text-white">
                    {formatINR(p.amount)} ({p.payment_mode})
                  </p>
                  <p className="text-xs text-slate-500">
                    {formatDate(p.payment_date)} • Receipt: {p.receipt_number}
                  </p>
                </div>
                {p.receipt_id && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      apiDownload(`/finance/receipts/${p.receipt_id}/pdf`, `${p.receipt_number}.pdf`)
                    }
                  >
                    <Download className="h-3.5 w-3.5 text-tealbrand-600" /> Download Receipt PDF
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
