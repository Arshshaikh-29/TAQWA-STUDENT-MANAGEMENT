"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart2,
  BookOpen,
  Building2,
  KeyRound,
  Link2,
  Plus,
  Shield,
  Users,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AcademicYear, Batch, SchoolClass, Subject } from "@/types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Modal,
  Select,
  Textarea,
  useToast,
} from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";

/* ==================== 1. ACADEMICS SETUP ==================== */
export function AcademicsSetupView() {
  const { toast } = useToast();
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [teachers, setTeachers] = useState<any[]>([]);
  const [assignments, setAssignments] = useState<any[]>([]);

  const [yearForm, setYearForm] = useState({ name: "2027-2028", start_date: "2027-06-01", end_date: "2028-04-30", is_current: false });
  const [classForm, setClassForm] = useState({ standard: 10, board: "Maharashtra State Board", division: "A" });
  const [batchForm, setBatchForm] = useState({ class_id: "", name: "", timing: "04:00 PM - 06:00 PM", room: "Room 202-A" });
  const [subForm, setSubForm] = useState({ class_id: "", name: "", code: "", total_chapters: 12 });
  const [asgnForm, setAsgnForm] = useState({ teacher_id: "", class_id: "", subject_id: "", academic_year_id: "" });

  const loadAll = useCallback(async () => {
    const [yrs, cls, bts, sbs, tchs, asgns] = await Promise.all([
      apiFetch<AcademicYear[]>("/academics/academic-years"),
      apiFetch<SchoolClass[]>("/academics/classes"),
      apiFetch<Batch[]>("/academics/batches"),
      apiFetch<Subject[]>("/academics/subjects"),
      apiFetch<any[]>("/teachers"),
      apiFetch<any[]>("/academics/assignments"),
    ]);
    setYears(yrs);
    setClasses(cls);
    setBatches(bts);
    setSubjects(sbs);
    setTeachers(tchs);
    setAssignments(asgns);
    const cy = yrs.find((y) => y.is_current) || yrs[0];
    if (cls[0]) {
      setBatchForm((f) => ({ ...f, class_id: f.class_id || String(cls[0].id) }));
      setSubForm((f) => ({ ...f, class_id: f.class_id || String(cls[0].id) }));
      setAsgnForm((f) => ({
        ...f,
        class_id: f.class_id || String(cls[0].id),
        teacher_id: f.teacher_id || (tchs[0] ? String(tchs[0].id) : ""),
        academic_year_id: f.academic_year_id || (cy ? String(cy.id) : ""),
      }));
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
          Classes, Batches, Subjects &amp; Faculty Assignments
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Customize Std 5th–12th across Maharashtra State Board, CBSE, ICSE, syllabus completion &amp; teacher scope.
        </p>
      </div>

      <div className="grid lg:grid-cols-4 gap-4">
        {/* Add Academic Year */}
        <Card className="p-4 space-y-3">
          <h3 className="font-semibold text-sm text-navy-900 dark:text-white">Academic Years ({years.length})</h3>
          <div className="flex flex-wrap gap-1.5">
            {years.map((y) => (
              <Badge key={y.id} variant={y.is_current ? "teal" : "neutral"}>
                {y.name} {y.is_current ? "(Active)" : ""}
              </Badge>
            ))}
          </div>
          <Input placeholder="e.g. 2027-2028" value={yearForm.name} onChange={(e) => setYearForm({ ...yearForm, name: e.target.value })} />
          <div className="grid grid-cols-2 gap-2">
            <Input type="date" value={yearForm.start_date} onChange={(e) => setYearForm({ ...yearForm, start_date: e.target.value })} />
            <Input type="date" value={yearForm.end_date} onChange={(e) => setYearForm({ ...yearForm, end_date: e.target.value })} />
          </div>
          <Button
            size="sm"
            variant="outline"
            className="w-full"
            onClick={async () => {
              try {
                await apiFetch("/academics/academic-years", { method: "POST", body: JSON.stringify(yearForm) });
                toast("Academic year created.");
                loadAll();
              } catch (e: any) {
                toast(e.message, "error");
              }
            }}
          >
            <Plus className="h-4 w-4" /> Add Year
          </Button>
        </Card>

        {/* Add Class */}
        <Card className="p-4 space-y-3">
          <h3 className="font-semibold text-sm text-navy-900 dark:text-white">Add Class &amp; Division ({classes.length})</h3>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <Label>Std (5-12)</Label>
              <Input type="number" min={5} max={12} value={classForm.standard} onChange={(e) => setClassForm({ ...classForm, standard: Number(e.target.value) })} />
            </div>
            <div>
              <Label>Division</Label>
              <Input value={classForm.division} onChange={(e) => setClassForm({ ...classForm, division: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Board</Label>
            <Select value={classForm.board} onChange={(e) => setClassForm({ ...classForm, board: e.target.value })}>
              <option value="Maharashtra State Board">Maharashtra State Board</option>
              <option value="CBSE">CBSE</option>
              <option value="ICSE">ICSE</option>
            </Select>
          </div>
          <Button
            size="sm"
            variant="primary"
            className="w-full"
            onClick={async () => {
              try {
                await apiFetch("/academics/classes", { method: "POST", body: JSON.stringify(classForm) });
                toast("Class added.");
                loadAll();
              } catch (e: any) {
                toast(e.message, "error");
              }
            }}
          >
            <Plus className="h-4 w-4" /> Create Class
          </Button>
        </Card>

        {/* Add Batch */}
        <Card className="p-4 space-y-3">
          <h3 className="font-semibold text-sm text-navy-900 dark:text-white">Add Batch &amp; Timing ({batches.length})</h3>
          <Select value={batchForm.class_id} onChange={(e) => setBatchForm({ ...batchForm, class_id: e.target.value })}>
            {classes.length === 0 ? <option value="">Create a class first</option> : classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
          <Input placeholder="Batch Name (e.g. Morning Batch)" value={batchForm.name} onChange={(e) => setBatchForm({ ...batchForm, name: e.target.value })} />
          <Input placeholder="Timing (07:30 AM - 09:30 AM)" value={batchForm.timing} onChange={(e) => setBatchForm({ ...batchForm, timing: e.target.value })} />
          <Button
            size="sm"
            variant="teal"
            className="w-full"
            disabled={classes.length === 0}
            onClick={async () => {
              try {
                await apiFetch("/academics/batches", {
                  method: "POST",
                  body: JSON.stringify({ ...batchForm, class_id: Number(batchForm.class_id) }),
                });
                toast("Batch created.");
                setBatchForm((f) => ({ ...f, name: "" }));
                loadAll();
              } catch (e: any) {
                toast(e.message, "error");
              }
            }}
          >
            <Plus className="h-4 w-4" /> Create Batch
          </Button>
        </Card>

        {/* Add Subject */}
        <Card className="p-4 space-y-3">
          <h3 className="font-semibold text-sm text-navy-900 dark:text-white">Add Subject ({subjects.length})</h3>
          <Select value={subForm.class_id} onChange={(e) => setSubForm({ ...subForm, class_id: e.target.value })}>
            {classes.length === 0 ? <option value="">Create a class first</option> : classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
          <div className="grid grid-cols-2 gap-2">
            <Input placeholder="Subject Name" value={subForm.name} onChange={(e) => setSubForm({ ...subForm, name: e.target.value })} />
            <Input placeholder="Code (MTH-10)" value={subForm.code} onChange={(e) => setSubForm({ ...subForm, code: e.target.value })} />
          </div>
          <Button
            size="sm"
            variant="primary"
            className="w-full"
            disabled={classes.length === 0}
            onClick={async () => {
              try {
                await apiFetch("/academics/subjects", {
                  method: "POST",
                  body: JSON.stringify({ ...subForm, class_id: Number(subForm.class_id) }),
                });
                toast("Subject added.");
                setSubForm((f) => ({ ...f, name: "", code: "" }));
                loadAll();
              } catch (e: any) {
                toast(e.message, "error");
              }
            }}
          >
            <Plus className="h-4 w-4" /> Add Subject
          </Button>
        </Card>
      </div>

      {/* Created Classes & Batches Overview */}
      {classes.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Configured Classes &amp; Batches ({classes.length})</CardTitle>
          </CardHeader>
          <CardContent className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {classes.map((c) => {
              const cBatches = batches.filter((b) => b.class_id === c.id);
              return (
                <div key={c.id} className="rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm text-navy-900 dark:text-white">{c.name}</span>
                    <Badge variant="navy">{c.board}</Badge>
                  </div>
                  <p className="text-slate-500">
                    Batches: {cBatches.length ? cBatches.map((b) => `${b.name} (${b.timing})`).join(" • ") : "No batches yet"}
                  </p>
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}

      {/* Assign Teacher to Subject & Class */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-tealbrand-600" />
            Faculty Subject Assignments ({assignments.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid sm:grid-cols-4 gap-2">
            <Select value={asgnForm.teacher_id} onChange={(e) => setAsgnForm({ ...asgnForm, teacher_id: e.target.value })}>
              {teachers.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
            </Select>
            <Select value={asgnForm.class_id} onChange={(e) => setAsgnForm({ ...asgnForm, class_id: e.target.value, subject_id: "" })}>
              {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
            <Select value={asgnForm.subject_id} onChange={(e) => setAsgnForm({ ...asgnForm, subject_id: e.target.value })}>
              <option value="">Select Subject</option>
              {subjects.filter((s) => String(s.class_id) === asgnForm.class_id).map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </Select>
            <Button
              variant="teal"
              onClick={async () => {
                if (!asgnForm.subject_id) return toast("Select a subject", "error");
                try {
                  await apiFetch("/academics/assignments", {
                    method: "POST",
                    body: JSON.stringify({
                      teacher_id: Number(asgnForm.teacher_id),
                      class_id: Number(asgnForm.class_id),
                      subject_id: Number(asgnForm.subject_id),
                      academic_year_id: Number(asgnForm.academic_year_id),
                    }),
                  });
                  toast("Teacher assigned.");
                  loadAll();
                } catch (e: any) {
                  toast(e.message, "error");
                }
              }}
            >
              Assign Faculty
            </Button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-navy-700 text-xs uppercase text-slate-500">
                  <th className="py-2 px-3">Teacher</th>
                  <th className="py-2 px-3">Class</th>
                  <th className="py-2 px-3">Subject</th>
                  <th className="py-2 px-3">Batch</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {assignments.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2.5 px-3 font-medium">{a.teacher_name}</td>
                    <td className="py-2.5 px-3">{a.class_name}</td>
                    <td className="py-2.5 px-3"><Badge variant="teal">{a.subject_name}</Badge></td>
                    <td className="py-2.5 px-3 text-xs text-slate-500">{a.batch_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Syllabus / Chapter Completion Tracker */}
      <Card>
        <CardHeader>
          <CardTitle>Subjects &amp; Chapter Completion Progress</CardTitle>
        </CardHeader>
        <CardContent className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {subjects.map((s) => {
            const pct = s.total_chapters ? Math.round((s.completed_chapters / s.total_chapters) * 100) : 0;
            const cls = classes.find((c) => c.id === s.class_id);
            return (
              <div key={s.id} className="rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-navy-900 dark:text-white text-sm">{s.name}</p>
                    <p className="text-slate-500">{cls?.name}</p>
                  </div>
                  <Badge variant="teal">{pct}%</Badge>
                </div>
                <div className="h-2 rounded-full bg-slate-200 dark:bg-navy-800 overflow-hidden">
                  <div className="h-full bg-tealbrand-600 rounded-full" style={{ width: `${pct}%` }} />
                </div>
                <div className="flex items-center justify-between pt-1">
                  <span className="text-slate-500">
                    {s.completed_chapters} / {s.total_chapters} chapters
                  </span>
                  <div className="flex gap-1">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-6 px-2 text-xs"
                      disabled={s.completed_chapters >= s.total_chapters}
                      onClick={async () => {
                        await apiFetch(`/academics/subjects/${s.id}/chapters`, {
                          method: "PATCH",
                          body: JSON.stringify({ completed_chapters: s.completed_chapters + 1 }),
                        });
                        toast("Chapter progress updated.");
                        loadAll();
                      }}
                    >
                      +1 Ch
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </div>
  );
}

/* ==================== 2. TEACHERS DIRECTORY & LEAVES ==================== */
export function TeachersDirectoryView() {
  const { toast } = useToast();
  const [teachers, setTeachers] = useState<any[]>([]);
  const [leaves, setLeaves] = useState<any[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [perfModal, setPerfModal] = useState<any>(null);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    qualification: "M.Sc., B.Ed",
    experience_years: 3,
    specialization: "Mathematics",
    joining_date: new Date().toISOString().slice(0, 10),
  });

  const load = useCallback(async () => {
    const [t, l] = await Promise.all([
      apiFetch<any[]>("/teachers"),
      apiFetch<any[]>("/teachers/leaves/list"),
    ]);
    setTeachers(t);
    setLeaves(l);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/teachers", {
        method: "POST",
        body: JSON.stringify({ ...form, experience_years: Number(form.experience_years) }),
      });
      toast("Faculty account created.");
      setCreateOpen(false);
      load();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Faculty &amp; Teacher Management
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Teacher profiles, explainable performance metrics &amp; leave approvals.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" /> Add Teacher
        </Button>
      </div>

      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
        {teachers.map((t) => (
          <Card key={t.id} className="p-5 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="font-semibold text-navy-900 dark:text-white">{t.full_name}</h3>
                <p className="text-xs font-mono text-tealbrand-700 dark:text-tealbrand-400">{t.employee_code}</p>
              </div>
              <Badge variant={t.is_active ? "teal" : "danger"}>{t.employment_status}</Badge>
            </div>
            <div className="text-xs text-slate-600 dark:text-slate-300 space-y-1">
              <p><b>Qualification:</b> {t.qualification}</p>
              <p><b>Specialization:</b> {t.specialization} ({t.experience_years} yrs)</p>
              <p><b>Contact:</b> {t.phone} • {t.email}</p>
            </div>
            <div className="flex flex-wrap gap-1 pt-1">
              {(t.assignments || []).map((a: any) => (
                <Badge key={a.assignment_id} variant="navy">
                  {a.subject_name}
                </Badge>
              ))}
            </div>
            <Button
              size="sm"
              variant="outline"
              className="w-full"
              onClick={async () => {
                const p = await apiFetch(`/teachers/${t.id}/performance`);
                setPerfModal(p);
              }}
            >
              <BarChart2 className="h-3.5 w-3.5 text-tealbrand-600" /> View Transparent Performance
            </Button>
          </Card>
        ))}
      </div>

      {/* Leave Requests */}
      <Card>
        <CardHeader>
          <CardTitle>Faculty Leave Requests ({leaves.length})</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {leaves.length === 0 ? (
            <p className="text-xs text-slate-500">No leave requests submitted.</p>
          ) : (
            leaves.map((lv) => (
              <div key={lv.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-navy-700 p-3 text-sm">
                <div>
                  <p className="font-semibold text-navy-900 dark:text-white">{lv.teacher_name}</p>
                  <p className="text-xs text-slate-500">
                    {formatDate(lv.start_date)} to {formatDate(lv.end_date)} • {lv.reason}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={lv.status === "Approved" ? "teal" : lv.status === "Rejected" ? "danger" : "navy"}>
                    {lv.status}
                  </Badge>
                  {lv.status === "Pending" && (
                    <>
                      <Button
                        size="sm"
                        variant="teal"
                        onClick={async () => {
                          await apiFetch(`/teachers/leaves/${lv.id}/review`, {
                            method: "PATCH",
                            body: JSON.stringify({ status: "Approved" }),
                          });
                          toast("Leave approved.");
                          load();
                        }}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={async () => {
                          await apiFetch(`/teachers/leaves/${lv.id}/review`, {
                            method: "PATCH",
                            body: JSON.stringify({ status: "Rejected" }),
                          });
                          toast("Leave rejected.");
                          load();
                        }}
                      >
                        Reject
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Add Faculty Member">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div><Label>Full Name *</Label><Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
            <div><Label>Teacher Gmail / Email *</Label><Input type="email" required placeholder="teacher@gmail.com" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
            <div><Label>Phone *</Label><Input required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
            <div><Label>Initial Password *</Label><Input type="password" required placeholder="Strong 8+ chars" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
            <div><Label>Qualification *</Label><Input required value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} /></div>
            <div><Label>Specialization *</Label><Input required value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })} /></div>
            <div><Label>Experience (Years)</Label><Input type="number" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: Number(e.target.value) })} /></div>
            <div><Label>Joining Date</Label><Input type="date" value={form.joining_date} onChange={(e) => setForm({ ...form, joining_date: e.target.value })} /></div>
          </div>
          <p className="text-[11px] text-slate-500">
            Registering a teacher with their Gmail address enables both Google Sign-In and email/password login.
          </p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary">Create Teacher</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={!!perfModal}
        onClose={() => setPerfModal(null)}
        title={`Explainable Metrics — ${perfModal?.teacher_name || ""}`}
        subtitle={perfModal?.methodology}
      >
        {perfModal && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {Object.entries(perfModal.metrics).map(([k, v]) => (
                <div key={k} className="rounded-xl border border-slate-200 dark:border-navy-700 p-3">
                  <p className="text-[11px] uppercase text-slate-500">{k.replace(/_/g, " ")}</p>
                  <p className="text-xl font-bold text-navy-900 dark:text-white mt-1">{String(v)}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

/* ==================== 3. PARENTS DIRECTORY ==================== */
export function ParentsDirectoryView() {
  const { toast } = useToast();
  const [parents, setParents] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    occupation: "",
    student_id: "",
  });

  const load = useCallback(async () => {
    const [p, s] = await Promise.all([
      apiFetch<any[]>("/parents"),
      apiFetch<{ items: any[] }>("/students?page_size=200"),
    ]);
    setParents(p);
    setStudents(s.items);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Parents &amp; Guardian Portal Accounts
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Parents can strictly access only their linked children&apos;s records.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Create Parent Account
        </Button>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {parents.map((p) => (
          <Card key={p.id} className="p-5 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="font-semibold text-navy-900 dark:text-white">{p.full_name}</h3>
                <p className="text-xs text-slate-500">{p.email} • {p.phone}</p>
              </div>
              <Badge variant="teal">{p.children.length} Child(ren)</Badge>
            </div>
            <div className="space-y-1.5">
              {p.children.map((c: any) => (
                <div key={c.student_id} className="flex items-center justify-between rounded-lg bg-slate-50 dark:bg-navy-900/50 px-3 py-2 text-xs">
                  <span className="font-medium">{c.full_name} ({c.student_code}) • {c.class_name}</span>
                  <Badge variant="navy">{c.relationship_type}</Badge>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Parent Account & Link Child">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiFetch("/parents", {
                method: "POST",
                body: JSON.stringify({
                  full_name: form.full_name,
                  email: form.email,
                  phone: form.phone,
                  password: form.password,
                  occupation: form.occupation || null,
                  student_ids: form.student_id ? [Number(form.student_id)] : [],
                }),
              });
              toast("Parent account created and linked.");
              setOpen(false);
              load();
            } catch (err: any) {
              toast(err.message, "error");
            }
          }}
          className="space-y-3"
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <div><Label>Parent Name *</Label><Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></div>
            <div><Label>Parent Gmail / Email *</Label><Input type="email" required placeholder="parent@gmail.com" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
            <div><Label>Phone *</Label><Input required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
            <div><Label>Password *</Label><Input type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
          </div>
          <div>
            <Label>Link Child Student</Label>
            <Select value={form.student_id} onChange={(e) => setForm({ ...form, student_id: e.target.value })}>
              <option value="">Select student...</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>{s.full_name} ({s.student_code})</option>
              ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary"><Link2 className="h-4 w-4" /> Create &amp; Link</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ==================== 4. SETTINGS, USERS & AUDIT LOGS ==================== */
export function SettingsAuditUsersView() {
  const { toast } = useToast();
  const [tab, setTab] = useState<"institute" | "users" | "audit">("institute");
  const [settings, setSettings] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [resetUser, setResetUser] = useState<any>(null);
  const [newPwd, setNewPwd] = useState("");
  const [editEmailUser, setEditEmailUser] = useState<any>(null);
  const [newEmail, setNewEmail] = useState("");
  const [createUserOpen, setCreateUserOpen] = useState(false);
  const [newUserForm, setNewUserForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    role_name: "admin",
    password: "",
  });

  const load = useCallback(async () => {
    const [s, u, l] = await Promise.all([
      apiFetch("/admin/institute/settings"),
      apiFetch<any[]>("/admin/users"),
      apiFetch<any[]>("/admin/audit-logs?limit=80"),
    ]);
    setSettings(s);
    setUsers(u);
    setLogs(l);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            System Settings, Users &amp; Security Audit Logs
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Institute configuration, geofence boundaries, account governance &amp; tamper-safe audit logs.
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant={tab === "institute" ? "primary" : "outline"} onClick={() => setTab("institute")}>
            <Building2 className="h-4 w-4" /> Institute Config
          </Button>
          <Button size="sm" variant={tab === "users" ? "primary" : "outline"} onClick={() => setTab("users")}>
            <Users className="h-4 w-4" /> Accounts ({users.length})
          </Button>
          <Button size="sm" variant={tab === "audit" ? "primary" : "outline"} onClick={() => setTab("audit")}>
            <Shield className="h-4 w-4" /> Audit Logs ({logs.length})
          </Button>
        </div>
      </div>

      {tab === "institute" && settings && (
        <Card className="p-5">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await apiFetch("/admin/institute/settings", {
                  method: "PUT",
                  body: JSON.stringify({
                    institute_name: settings.institute_name,
                    address: settings.address,
                    contact_phone: settings.contact_phone,
                    principal_name: settings.principal_name,
                    geofence_latitude: Number(settings.geofence_latitude),
                    geofence_longitude: Number(settings.geofence_longitude),
                    geofence_radius_meters: Number(settings.geofence_radius_meters),
                    low_attendance_threshold: Number(settings.low_attendance_threshold),
                  }),
                });
                toast("Institute configuration updated.");
              } catch (err: any) {
                toast(err.message, "error");
              }
            }}
            className="space-y-4"
          >
            <div className="grid sm:grid-cols-2 gap-4">
              <div><Label>Institute Name</Label><Input value={settings.institute_name} onChange={(e) => setSettings({ ...settings, institute_name: e.target.value })} /></div>
              <div><Label>Contact Number</Label><Input value={settings.contact_phone} onChange={(e) => setSettings({ ...settings, contact_phone: e.target.value })} /></div>
              <div className="sm:col-span-2"><Label>Address</Label><Textarea value={settings.address} onChange={(e) => setSettings({ ...settings, address: e.target.value })} /></div>
              <div><Label>Principal Name (For Report Cards)</Label><Input value={settings.principal_name} onChange={(e) => setSettings({ ...settings, principal_name: e.target.value })} /></div>
              <div><Label>Low Attendance Alert Threshold (%)</Label><Input type="number" value={settings.low_attendance_threshold} onChange={(e) => setSettings({ ...settings, low_attendance_threshold: e.target.value })} /></div>
              <div><Label>Geofence Latitude (Mumbra)</Label><Input type="number" step="0.0001" value={settings.geofence_latitude} onChange={(e) => setSettings({ ...settings, geofence_latitude: e.target.value })} /></div>
              <div><Label>Geofence Longitude</Label><Input type="number" step="0.0001" value={settings.geofence_longitude} onChange={(e) => setSettings({ ...settings, geofence_longitude: e.target.value })} /></div>
              <div><Label>Geofence Radius (Meters)</Label><Input type="number" value={settings.geofence_radius_meters} onChange={(e) => setSettings({ ...settings, geofence_radius_meters: e.target.value })} /></div>
            </div>
            <div className="flex justify-end">
              <Button type="submit" variant="teal">Save Configuration</Button>
            </div>
          </form>
        </Card>
      )}

      {tab === "users" && (
        <Card>
          <CardHeader>
            <CardTitle>Registered Portal Accounts &amp; Gmail Binding</CardTitle>
            <Button size="sm" variant="teal" onClick={() => setCreateUserOpen(true)}>
              <Plus className="h-4 w-4" /> Create Admin / Account
            </Button>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                  <th className="py-3 px-4">User &amp; Gmail</th>
                  <th className="py-3 px-4">Role</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Security Controls</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-navy-900 dark:text-white">{u.full_name}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                    </td>
                    <td className="py-3 px-4 capitalize"><Badge variant="navy">{u.role.replace("_", " ")}</Badge></td>
                    <td className="py-3 px-4"><Badge variant={u.is_active ? "teal" : "danger"}>{u.is_active ? "Active" : "Deactivated"}</Badge></td>
                    <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setEditEmailUser(u);
                          setNewEmail(u.email);
                        }}
                      >
                        Bind Gmail
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => setResetUser(u)}>
                        <KeyRound className="h-3.5 w-3.5" /> Reset Password
                      </Button>
                      {u.role !== "super_admin" && (
                        <Button
                          size="sm"
                          variant={u.is_active ? "danger" : "teal"}
                          onClick={async () => {
                            await apiFetch(`/admin/users/${u.id}`, {
                              method: "PATCH",
                              body: JSON.stringify({ is_active: !u.is_active }),
                            });
                            toast(u.is_active ? "Account deactivated & sessions revoked." : "Account reactivated.");
                            load();
                          }}
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {tab === "audit" && (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 uppercase text-slate-500">
                  <th className="py-3 px-4">Timestamp</th>
                  <th className="py-3 px-4">Actor</th>
                  <th className="py-3 px-4">Action</th>
                  <th className="py-3 px-4">Entity</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">IP</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2.5 px-4 whitespace-nowrap text-slate-500">{new Date(l.created_at).toLocaleString("en-IN")}</td>
                    <td className="py-2.5 px-4 font-medium text-navy-900 dark:text-white">{l.actor_name}</td>
                    <td className="py-2.5 px-4 font-mono text-tealbrand-700 dark:text-tealbrand-300">{l.action}</td>
                    <td className="py-2.5 px-4">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""}</td>
                    <td className="py-2.5 px-4"><Badge variant={l.status === "success" ? "teal" : "danger"}>{l.status}</Badge></td>
                    <td className="py-2.5 px-4 font-mono text-slate-500">{l.ip_address || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Modal open={!!resetUser} onClose={() => setResetUser(null)} title={`Reset Password — ${resetUser?.full_name || ""}`}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiFetch(`/admin/users/${resetUser.id}/reset-password`, {
                method: "POST",
                body: JSON.stringify({ new_password: newPwd, must_change_password: true }),
              });
              toast("Password reset and active sessions revoked.");
              setResetUser(null);
              setNewPwd("");
            } catch (err: any) {
              toast(err.message, "error");
            }
          }}
          className="space-y-3"
        >
          <div>
            <Label>New Strong Password (8+ chars, Upper/Lower/Digit/Symbol)</Label>
            <Input type="password" required value={newPwd} onChange={(e) => setNewPwd(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setResetUser(null)}>Cancel</Button>
            <Button type="submit" variant="primary">Reset &amp; Revoke Sessions</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={!!editEmailUser}
        onClose={() => setEditEmailUser(null)}
        title={`Bind Gmail / Update Email — ${editEmailUser?.full_name || ""}`}
        subtitle="Setting a verified @gmail.com address enables one-click Google Sign-In for this account."
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiFetch(`/admin/users/${editEmailUser.id}`, {
                method: "PATCH",
                body: JSON.stringify({ email: newEmail.trim() }),
              });
              toast("Account email / Gmail updated.");
              setEditEmailUser(null);
              load();
            } catch (err: any) {
              toast(err.message, "error");
            }
          }}
          className="space-y-3"
        >
          <div>
            <Label>Gmail / Email Address *</Label>
            <Input
              type="email"
              required
              placeholder="name@gmail.com"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEditEmailUser(null)}>Cancel</Button>
            <Button type="submit" variant="teal">Save Gmail</Button>
          </div>
        </form>
      </Modal>

      <Modal open={createUserOpen} onClose={() => setCreateUserOpen(false)} title="Create Co-Admin / Portal Account">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiFetch("/admin/users", {
                method: "POST",
                body: JSON.stringify(newUserForm),
              });
              toast("Account created successfully.");
              setCreateUserOpen(false);
              setNewUserForm({ full_name: "", email: "", phone: "", role_name: "admin", password: "" });
              load();
            } catch (err: any) {
              toast(err.message, "error");
            }
          }}
          className="space-y-3"
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <div><Label>Full Name *</Label><Input required value={newUserForm.full_name} onChange={(e) => setNewUserForm({ ...newUserForm, full_name: e.target.value })} /></div>
            <div><Label>Gmail / Email *</Label><Input type="email" required placeholder="admin@gmail.com" value={newUserForm.email} onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })} /></div>
            <div><Label>Phone</Label><Input value={newUserForm.phone} onChange={(e) => setNewUserForm({ ...newUserForm, phone: e.target.value })} /></div>
            <div>
              <Label>Role *</Label>
              <Select value={newUserForm.role_name} onChange={(e) => setNewUserForm({ ...newUserForm, role_name: e.target.value })}>
                <option value="admin">Co-Admin</option>
                <option value="super_admin">Super Admin</option>
              </Select>
            </div>
          </div>
          <div><Label>Strong Password *</Label><Input type="password" required placeholder="8+ chars, Upper/Lower/Digit/Symbol" value={newUserForm.password} onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateUserOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary">Create Account</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
