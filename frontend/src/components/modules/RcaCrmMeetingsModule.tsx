"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  MessageSquarePlus,
  Plus,
  Sparkles,
  UserPlus,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AcademicYear, SchoolClass } from "@/types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Label,
  Modal,
  Select,
  Textarea,
  useToast,
} from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";

/* ==================== 1. ROOT CAUSE ANALYSIS (RCA) ==================== */
export function RcaModule() {
  const { toast } = useToast();
  const [overview, setOverview] = useState<any[]>([]);
  const [records, setRecords] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [planOpen, setPlanOpen] = useState(false);
  const [remarkOpen, setRemarkOpen] = useState(false);

  const [planForm, setPlanForm] = useState({
    weak_topics: "",
    teacher_observations: "",
    remedial_plan: "",
    extra_practice_assigned: "",
    status: "In Progress",
  });
  const [remarkForm, setRemarkForm] = useState({
    category: "Academic",
    remark: "",
    visible_to_parent: true,
  });

  const loadRca = useCallback(async () => {
    try {
      const [ov, recs] = await Promise.all([
        apiFetch<any[]>("/engagement/rca/overview"),
        apiFetch<any[]>("/engagement/rca/records"),
      ]);
      setOverview(ov);
      setRecords(recs);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [toast]);

  useEffect(() => {
    loadRca();
  }, [loadRca]);

  async function savePlan(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    try {
      await apiFetch("/engagement/rca/records", {
        method: "POST",
        body: JSON.stringify({
          student_id: selected.student_id,
          weak_topics: planForm.weak_topics
            .split(",")
            .map((x) => x.trim())
            .filter(Boolean),
          teacher_observations: planForm.teacher_observations,
          remedial_plan: planForm.remedial_plan,
          extra_practice_assigned: planForm.extra_practice_assigned,
          status: planForm.status,
        }),
      });
      toast("RCA remedial plan saved.");
      setPlanOpen(false);
      setPlanForm({
        weak_topics: "",
        teacher_observations: "",
        remedial_plan: "",
        extra_practice_assigned: "",
        status: "In Progress",
      });
      loadRca();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function saveRemark(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    try {
      await apiFetch("/engagement/remarks", {
        method: "POST",
        body: JSON.stringify({
          student_id: selected.student_id,
          ...remarkForm,
        }),
      });
      toast("Student remark recorded.");
      setRemarkOpen(false);
      setRemarkForm({ category: "Academic", remark: "", visible_to_parent: true });
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
          Root Cause Analysis (RCA) &amp; Academic Mentoring
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Explainable academic support indicators clearly separating Measured Institute Data from Advisory Recommendations.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        {overview.map((item) => (
          <Card key={item.student_id} className="p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="font-semibold text-navy-900 dark:text-white">{item.student_name}</h3>
                <p className="text-xs text-slate-500">
                  {item.student_code} • {item.class_name}
                </p>
              </div>
              <Badge
                variant={
                  item.support_priority === "High Support Priority"
                    ? "danger"
                    : item.support_priority === "Moderate Support"
                    ? "navy"
                    : "teal"
                }
              >
                {item.support_priority}
              </Badge>
            </div>

            {/* MEASURED DATA */}
            <div className="rounded-xl bg-slate-50 dark:bg-navy-900/50 border border-slate-200 dark:border-navy-700 p-3.5 space-y-2">
              <p className="text-[11px] font-bold uppercase tracking-wider text-navy-700 dark:text-tealbrand-300 flex items-center gap-1.5">
                <Activity className="h-3.5 w-3.5" /> Measured Institute Data
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div>
                  <span className="text-slate-500 block">Attendance</span>
                  <span className="font-bold text-navy-900 dark:text-white">
                    {item.measured_data.attendance_percent}%
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Homework</span>
                  <span className="font-bold text-navy-900 dark:text-white">
                    {item.measured_data.homework_completion_percent}%
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Avg Marks</span>
                  <span className="font-bold text-navy-900 dark:text-white">
                    {item.measured_data.overall_exam_percent ?? "N/A"}%
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Exam Trend</span>
                  <span className="font-bold text-navy-900 dark:text-white">
                    {item.measured_data.exam_trend}
                  </span>
                </div>
              </div>
              {item.measured_data.weak_subjects?.length > 0 && (
                <p className="text-xs text-red-600 dark:text-red-400">
                  Subjects needing reinforcement: {item.measured_data.weak_subjects.join(", ")}
                </p>
              )}
            </div>

            {/* ADVISORY RECOMMENDATIONS */}
            <div className="rounded-xl bg-tealbrand-50/70 dark:bg-tealbrand-950/30 border border-tealbrand-200 dark:border-tealbrand-800/70 p-3.5 space-y-1.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-tealbrand-800 dark:text-tealbrand-300 flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5" /> Rule-Based Advisory Suggestions (Distinct from Measured Data)
              </p>
              <ul className="list-disc pl-4 text-xs text-slate-700 dark:text-slate-200 space-y-1">
                {item.advisory_recommendations.map((rec: string, i: number) => (
                  <li key={i}>{rec}</li>
                ))}
              </ul>
            </div>

            <div className="flex flex-wrap gap-2 justify-end pt-1">
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setSelected(item);
                  setRemarkOpen(true);
                }}
              >
                <MessageSquarePlus className="h-3.5 w-3.5" /> Add Remark
              </Button>
              <Button
                size="sm"
                variant="primary"
                onClick={() => {
                  setSelected(item);
                  setPlanOpen(true);
                }}
              >
                <ClipboardList className="h-3.5 w-3.5" /> Log Remedial Plan
              </Button>
            </div>
          </Card>
        ))}
      </div>

      {/* Saved Remedial Plans */}
      {records.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Active Remedial &amp; Mentoring Action Plans</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {records.map((r) => (
              <div
                key={r.id}
                className="rounded-xl border border-slate-200 dark:border-navy-700 p-4 text-sm space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-navy-900 dark:text-white">
                    {r.student_name} ({r.student_code})
                  </span>
                  <div className="flex items-center gap-2">
                    <Badge variant="teal">{r.status}</Badge>
                    <Select
                      className="h-7 text-xs w-32"
                      value={r.status}
                      onChange={async (e) => {
                        await apiFetch(`/engagement/rca/records/${r.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: e.target.value }),
                        });
                        toast("RCA status updated.");
                        loadRca();
                      }}
                    >
                      <option value="Open">Open</option>
                      <option value="In Progress">In Progress</option>
                      <option value="Improved">Improved</option>
                      <option value="Resolved">Resolved</option>
                    </Select>
                  </div>
                </div>
                {r.weak_topics?.length > 0 && (
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    <b>Weak Topics:</b> {r.weak_topics.join(", ")}
                  </p>
                )}
                {r.teacher_observations && (
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    <b>Observation:</b> {r.teacher_observations}
                  </p>
                )}
                {r.remedial_plan && (
                  <p className="text-xs text-tealbrand-700 dark:text-tealbrand-300">
                    <b>Remedial Plan:</b> {r.remedial_plan}
                  </p>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Modal open={planOpen} onClose={() => setPlanOpen(false)} title={`Remedial Plan — ${selected?.student_name || ""}`}>
        <form onSubmit={savePlan} className="space-y-3">
          <div>
            <Label>Weak Topics (comma separated)</Label>
            <Input
              placeholder="Quadratic Equations, Refraction of Light"
              value={planForm.weak_topics}
              onChange={(e) => setPlanForm({ ...planForm, weak_topics: e.target.value })}
            />
          </div>
          <div>
            <Label>Teacher Observations *</Label>
            <Textarea
              required
              value={planForm.teacher_observations}
              onChange={(e) => setPlanForm({ ...planForm, teacher_observations: e.target.value })}
            />
          </div>
          <div>
            <Label>Remedial Lectures / Mentoring Plan *</Label>
            <Textarea
              required
              value={planForm.remedial_plan}
              onChange={(e) => setPlanForm({ ...planForm, remedial_plan: e.target.value })}
            />
          </div>
          <div>
            <Label>Additional Practice Assigned</Label>
            <Input
              value={planForm.extra_practice_assigned}
              onChange={(e) => setPlanForm({ ...planForm, extra_practice_assigned: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setPlanOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal">
              Save RCA Action Plan
            </Button>
          </div>
        </form>
      </Modal>

      <Modal open={remarkOpen} onClose={() => setRemarkOpen(false)} title={`Add Remark — ${selected?.student_name || ""}`}>
        <form onSubmit={saveRemark} className="space-y-3">
          <div>
            <Label>Category</Label>
            <Select
              value={remarkForm.category}
              onChange={(e) => setRemarkForm({ ...remarkForm, category: e.target.value })}
            >
              <option value="Academic">Academic</option>
              <option value="Attendance">Attendance</option>
              <option value="Homework">Homework</option>
              <option value="Conduct">Conduct</option>
              <option value="Appreciation">Appreciation</option>
            </Select>
          </div>
          <div>
            <Label>Remark *</Label>
            <Textarea
              required
              value={remarkForm.remark}
              onChange={(e) => setRemarkForm({ ...remarkForm, remark: e.target.value })}
            />
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={remarkForm.visible_to_parent}
              onChange={(e) => setRemarkForm({ ...remarkForm, visible_to_parent: e.target.checked })}
              className="accent-tealbrand-600"
            />
            Visible in Parent &amp; Student Portal
          </label>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRemarkOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Save Remark
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ==================== 2. ADMISSION CRM ==================== */
const CRM_STATUSES = ["New", "Contacted", "Interested", "Follow-up", "Admitted", "Not Interested"];

export function AdmissionCrmModule() {
  const { toast } = useToast();
  const [enquiries, setEnquiries] = useState<any[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [convertModal, setConvertModal] = useState<any>(null);

  const [form, setForm] = useState({
    student_name: "",
    parent_name: "",
    parent_contact: "",
    interested_standard: 10,
    board: "Maharashtra State Board",
    source: "Walk-in",
    status: "New",
    follow_up_date: new Date(Date.now() + 2 * 86400000).toISOString().slice(0, 10),
    remarks: "",
  });

  const [convForm, setConvForm] = useState({
    date_of_birth: "2011-05-01",
    gender: "Male",
    class_id: "",
    academic_year_id: "",
    address: "Mumbra, Maharashtra",
  });

  const loadEnquiries = useCallback(async () => {
    const qs = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
    const data = await apiFetch<any[]>(`/engagement/enquiries${qs}`);
    setEnquiries(data);
  }, [statusFilter]);

  useEffect(() => {
    loadEnquiries();
    Promise.all([
      apiFetch<SchoolClass[]>("/academics/classes"),
      apiFetch<AcademicYear[]>("/academics/academic-years"),
    ]).then(([cls, yrs]) => {
      setClasses(cls);
      setYears(yrs);
      const cy = yrs.find((y) => y.is_current) || yrs[0];
      setConvForm((f) => ({
        ...f,
        class_id: cls[0] ? String(cls[0].id) : "",
        academic_year_id: cy ? String(cy.id) : "",
      }));
    });
  }, [loadEnquiries]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/engagement/enquiries", {
        method: "POST",
        body: JSON.stringify({ ...form, interested_standard: Number(form.interested_standard) }),
      });
      toast("Admission enquiry logged.");
      setCreateOpen(false);
      setForm((f) => ({ ...f, student_name: "", parent_name: "", parent_contact: "", remarks: "" }));
      loadEnquiries();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handleConvert(e: React.FormEvent) {
    e.preventDefault();
    if (!convertModal) return;
    try {
      const res = await apiFetch<{ student_code: string }>(
        `/engagement/enquiries/${convertModal.id}/convert`,
        {
          method: "POST",
          body: JSON.stringify({
            ...convForm,
            class_id: Number(convForm.class_id),
            academic_year_id: Number(convForm.academic_year_id),
          }),
        }
      );
      toast(`Admitted! Assigned Student ID: ${res.student_code}`);
      setConvertModal(null);
      loadEnquiries();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Admission CRM &amp; Enquiry Pipeline
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track walk-ins, counsellor follow-ups, and convert enquiries into admitted students in one click.
          </p>
        </div>
        <div className="flex gap-2">
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-40 h-9 text-xs"
          >
            <option value="">All Statuses</option>
            {CRM_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </Select>
          <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" /> New Enquiry
          </Button>
        </div>
      </div>

      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                <th className="py-3 px-4">Student &amp; Parent</th>
                <th className="py-3 px-4">Target Class / Board</th>
                <th className="py-3 px-4">Follow-Up</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
              {enquiries.map((e) => (
                <tr key={e.id}>
                  <td className="py-3 px-4">
                    <div className="font-semibold text-navy-900 dark:text-white">{e.student_name}</div>
                    <div className="text-xs text-slate-500">
                      {e.parent_name} • {e.parent_contact}
                    </div>
                    {e.remarks && <div className="text-xs text-slate-400 mt-0.5">{e.remarks}</div>}
                  </td>
                  <td className="py-3 px-4">
                    Std {e.interested_standard} • <Badge variant="navy">{e.board}</Badge>
                  </td>
                  <td className="py-3 px-4 text-xs">{formatDate(e.follow_up_date)}</td>
                  <td className="py-3 px-4">
                    <Select
                      className="h-8 text-xs w-36"
                      value={e.status}
                      disabled={!!e.converted_student_id}
                      onChange={async (ev) => {
                        await apiFetch(`/engagement/enquiries/${e.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: ev.target.value }),
                        });
                        toast("Status updated.");
                        loadEnquiries();
                      }}
                    >
                      {CRM_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </Select>
                  </td>
                  <td className="py-3 px-4 text-right">
                    {e.converted_student_id ? (
                      <Badge variant="teal">Admitted</Badge>
                    ) : (
                      <Button size="sm" variant="teal" onClick={() => setConvertModal(e)}>
                        <UserPlus className="h-3.5 w-3.5" /> Convert
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Log New Admission Enquiry">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Student Name *</Label>
              <Input required value={form.student_name} onChange={(e) => setForm({ ...form, student_name: e.target.value })} />
            </div>
            <div>
              <Label>Parent / Guardian Name *</Label>
              <Input required value={form.parent_name} onChange={(e) => setForm({ ...form, parent_name: e.target.value })} />
            </div>
            <div>
              <Label>Parent Contact *</Label>
              <Input required value={form.parent_contact} onChange={(e) => setForm({ ...form, parent_contact: e.target.value })} />
            </div>
            <div>
              <Label>Interested Standard (5–12) *</Label>
              <Input
                type="number"
                min={5}
                max={12}
                required
                value={form.interested_standard}
                onChange={(e) => setForm({ ...form, interested_standard: Number(e.target.value) })}
              />
            </div>
            <div>
              <Label>Board *</Label>
              <Select value={form.board} onChange={(e) => setForm({ ...form, board: e.target.value })}>
                <option value="Maharashtra State Board">Maharashtra State Board</option>
                <option value="CBSE">CBSE</option>
                <option value="ICSE">ICSE</option>
              </Select>
            </div>
            <div>
              <Label>Next Follow-Up Date</Label>
              <Input type="date" value={form.follow_up_date} onChange={(e) => setForm({ ...form, follow_up_date: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Counsellor Remarks</Label>
            <Textarea value={form.remarks} onChange={(e) => setForm({ ...form, remarks: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary">Save Enquiry</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={!!convertModal}
        onClose={() => setConvertModal(null)}
        title={`Convert to Student — ${convertModal?.student_name || ""}`}
      >
        <form onSubmit={handleConvert} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Date of Birth *</Label>
              <Input type="date" required value={convForm.date_of_birth} onChange={(e) => setConvForm({ ...convForm, date_of_birth: e.target.value })} />
            </div>
            <div>
              <Label>Gender *</Label>
              <Select value={convForm.gender} onChange={(e) => setConvForm({ ...convForm, gender: e.target.value })}>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </Select>
            </div>
            <div>
              <Label>Assign Class *</Label>
              <Select value={convForm.class_id} onChange={(e) => setConvForm({ ...convForm, class_id: e.target.value })}>
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Academic Year *</Label>
              <Select value={convForm.academic_year_id} onChange={(e) => setConvForm({ ...convForm, academic_year_id: e.target.value })}>
                {years.map((y) => (
                  <option key={y.id} value={y.id}>{y.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div>
            <Label>Address *</Label>
            <Textarea required value={convForm.address} onChange={(e) => setConvForm({ ...convForm, address: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setConvertModal(null)}>Cancel</Button>
            <Button type="submit" variant="teal">Confirm Admission</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ==================== 3. PARENT MEETINGS ==================== */
export function MeetingsView({ canManage = false }: { canManage?: boolean }) {
  const { toast } = useToast();
  const [meetings, setMeetings] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    title: "Academic Progress Review PTM",
    student_id: "",
    meeting_date: new Date(Date.now() + 2 * 86400000).toISOString().slice(0, 10),
    time_slot: "11:00 AM - 11:30 AM",
    academic_concerns: "",
  });

  const load = useCallback(async () => {
    const data = await apiFetch<any[]>("/engagement/meetings");
    setMeetings(data);
  }, []);

  useEffect(() => {
    load();
    if (canManage) {
      apiFetch<{ items: any[] }>("/students?page_size=200").then((res) => {
        setStudents(res.items);
        if (res.items[0]) setForm((f) => ({ ...f, student_id: String(res.items[0].id) }));
      });
    }
  }, [canManage, load]);

  async function handleSchedule(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/engagement/meetings", {
        method: "POST",
        body: JSON.stringify({ ...form, student_id: Number(form.student_id) }),
      });
      toast("Parent meeting scheduled.");
      setOpen(false);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Parent-Teacher Meetings (PTM)
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Schedule slots, track attendance, academic concerns &amp; follow-up action items.
          </p>
        </div>
        {canManage && (
          <Button variant="primary" size="sm" onClick={() => setOpen(true)}>
            <CalendarClock className="h-4 w-4" /> Schedule Meeting
          </Button>
        )}
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {meetings.length === 0 ? (
          <Card className="p-6 md:col-span-2">
            <EmptyState title="No meetings scheduled" description="Scheduled parent meetings will appear here." />
          </Card>
        ) : (
          meetings.map((m) => (
            <Card key={m.id} className="p-5 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-navy-900 dark:text-white">{m.title}</h3>
                  <p className="text-xs text-slate-500">
                    Student: {m.student_name} • Guardian: {m.guardian_name}
                  </p>
                </div>
                <Badge variant={m.status === "Completed" ? "teal" : "navy"}>{m.status}</Badge>
              </div>
              <p className="text-xs font-medium text-tealbrand-700 dark:text-tealbrand-300">
                {formatDate(m.meeting_date)} • {m.time_slot} • Faculty: {m.teacher_name}
              </p>
              {m.academic_concerns && (
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  <b>Concerns:</b> {m.academic_concerns}
                </p>
              )}
              {m.follow_up_actions && (
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  <b>Follow-up:</b> {m.follow_up_actions}
                </p>
              )}
              {canManage && m.status === "Scheduled" && (
                <div className="pt-2 border-t border-slate-100 dark:border-navy-800 flex justify-end">
                  <Button
                    size="sm"
                    variant="teal"
                    onClick={async () => {
                      await apiFetch(`/engagement/meetings/${m.id}`, {
                        method: "PATCH",
                        body: JSON.stringify({
                          status: "Completed",
                          parent_attended: true,
                          meeting_remarks: "Constructive review completed with parent.",
                          follow_up_actions: "Review next weekly test progress.",
                        }),
                      });
                      toast("Meeting marked completed.");
                      load();
                    }}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Mark Attended &amp; Complete
                  </Button>
                </div>
              )}
            </Card>
          ))
        )}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Schedule Parent Meeting">
        <form onSubmit={handleSchedule} className="space-y-3">
          <div>
            <Label>Meeting Title *</Label>
            <Input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Student *</Label>
              <Select value={form.student_id} onChange={(e) => setForm({ ...form, student_id: e.target.value })}>
                {students.map((s) => (
                  <option key={s.id} value={s.id}>{s.full_name} ({s.student_code})</option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Date *</Label>
              <Input type="date" required value={form.meeting_date} onChange={(e) => setForm({ ...form, meeting_date: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Time Slot *</Label>
            <Input required value={form.time_slot} onChange={(e) => setForm({ ...form, time_slot: e.target.value })} />
          </div>
          <div>
            <Label>Academic Concerns / Agenda</Label>
            <Textarea value={form.academic_concerns} onChange={(e) => setForm({ ...form, academic_concerns: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary">Schedule</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ==================== 4. NOTIFICATION CENTRE ==================== */
export function NotificationsView({ canSend = false }: { canSend?: boolean }) {
  const { toast } = useToast();
  const [items, setItems] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    target_role: "all",
    category: "Announcements",
    title: "",
    message: "",
  });

  const load = useCallback(async () => {
    const data = await apiFetch<any[]>("/engagement/notifications");
    setItems(data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/engagement/notifications", {
        method: "POST",
        body: JSON.stringify(form),
      });
      toast("Notification broadcast sent.");
      setOpen(false);
      setForm({ target_role: "all", category: "Announcements", title: "", message: "" });
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Notification Centre
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Institute announcements, exam notices, homework reminders, fee alerts &amp; timetable updates.
          </p>
        </div>
        {canSend && (
          <Button variant="primary" size="sm" onClick={() => setOpen(true)}>
            <Bell className="h-4 w-4" /> Send Notice
          </Button>
        )}
      </div>

      <div className="space-y-3">
        {items.map((n) => (
          <Card key={n.id} className="p-4 flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1 flex-1 min-w-[220px]">
              <div className="flex items-center gap-2">
                <Badge variant="teal">{n.category}</Badge>
                <span className="text-[11px] text-slate-400">{formatDate(n.created_at)}</span>
              </div>
              <h3 className="font-semibold text-navy-900 dark:text-white text-sm">{n.title}</h3>
              <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{n.message}</p>
            </div>
            {!n.is_read && (
              <Button
                size="sm"
                variant="outline"
                onClick={async () => {
                  await apiFetch(`/engagement/notifications/${n.id}/read`, { method: "PATCH" });
                  load();
                }}
              >
                Mark Read
              </Button>
            )}
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Broadcast Notification">
        <form onSubmit={handleSend} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Audience</Label>
              <Select value={form.target_role} onChange={(e) => setForm({ ...form, target_role: e.target.value })}>
                <option value="all">All Portals</option>
                <option value="teacher">Teachers Only</option>
                <option value="student">Students Only</option>
                <option value="parent">Parents Only</option>
              </Select>
            </div>
            <div>
              <Label>Category</Label>
              <Select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {["Announcements", "Examinations", "Homework", "Attendance", "Marks", "Fees", "Timetable", "Parent Meetings", "Notices"].map(
                  (c) => (
                    <option key={c} value={c}>{c}</option>
                  )
                )}
              </Select>
            </div>
          </div>
          <div>
            <Label>Title *</Label>
            <Input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div>
            <Label>Message *</Label>
            <Textarea required value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="teal">Publish Notice</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
