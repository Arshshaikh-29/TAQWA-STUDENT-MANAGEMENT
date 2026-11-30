"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Award,
  BarChart3,
  FileText,
  Plus,
  Save,
  TrendingDown,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiDownload, apiFetch } from "@/lib/api";
import { AcademicYear, SchoolClass, StudentRecord, Subject } from "@/types";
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
  useToast,
} from "@/components/ui/primitives";

const EXAM_CATEGORIES = [
  "Weekly Test",
  "Chapter Test",
  "Unit Test",
  "Preliminary Examination",
  "Board Preparation",
  "Mock Examination",
];

export function ExaminationsModule({ role }: { role: "admin" | "teacher" }) {
  const { toast } = useToast();
  const [exams, setExams] = useState<any[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);

  const [selectedExam, setSelectedExam] = useState<any>(null);
  const [perfData, setPerfData] = useState<any>(null);
  const [templateChoice, setTemplateChoice] = useState("SSC");

  const [createOpen, setCreateOpen] = useState(false);
  const [marksOpen, setMarksOpen] = useState(false);
  const [activeExamSubjectId, setActiveExamSubjectId] = useState("");
  const [classStudents, setClassStudents] = useState<StudentRecord[]>([]);
  const [markInputs, setMarkInputs] = useState<Record<number, { val: string; absent: boolean }>>({});

  const [form, setForm] = useState({
    name: "",
    category: "Unit Test",
    class_id: "",
    academic_year_id: "",
    board_template: "SSC",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date().toISOString().slice(0, 10),
    selected_subject_ids: [] as number[],
    max_marks: 100,
    passing_marks: 35,
  });

  const loadExams = useCallback(async () => {
    try {
      const data = await apiFetch<any[]>("/examinations");
      setExams(data);
      if (data[0] && !selectedExam) {
        setSelectedExam(data[0]);
        setTemplateChoice(data[0].board_template || "SSC");
      }
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [selectedExam, toast]);

  useEffect(() => {
    Promise.all([
      apiFetch<SchoolClass[]>("/academics/classes"),
      apiFetch<Subject[]>("/academics/subjects"),
      apiFetch<AcademicYear[]>("/academics/academic-years"),
    ]).then(([cls, sbs, yrs]) => {
      setClasses(cls);
      setSubjects(sbs);
      setYears(yrs);
      const cy = yrs.find((y) => y.is_current) || yrs[0];
      if (cls[0] && cy) {
        setForm((f) => ({
          ...f,
          class_id: String(cls[0].id),
          academic_year_id: String(cy.id),
        }));
      }
    });
    loadExams();
  }, [loadExams]);

  const loadPerformance = useCallback(async (examId: number) => {
    try {
      const p = await apiFetch(`/examinations/${examId}/performance`);
      setPerfData(p);
    } catch {
      setPerfData(null);
    }
  }, []);

  useEffect(() => {
    if (selectedExam?.id) {
      loadPerformance(selectedExam.id);
    }
  }, [selectedExam, loadPerformance]);

  async function handleCreateExam(e: React.FormEvent) {
    e.preventDefault();
    if (form.selected_subject_ids.length === 0) {
      toast("Select at least one subject.", "error");
      return;
    }
    try {
      const created = await apiFetch("/examinations", {
        method: "POST",
        body: JSON.stringify({
          name: form.name,
          category: form.category,
          class_id: Number(form.class_id),
          academic_year_id: Number(form.academic_year_id),
          board_template: form.board_template,
          start_date: form.start_date,
          end_date: form.end_date,
          subjects: form.selected_subject_ids.map((sid) => ({
            subject_id: sid,
            max_marks: Number(form.max_marks),
            passing_marks: Number(form.passing_marks),
          })),
        }),
      });
      toast("Examination created successfully.");
      setCreateOpen(false);
      setSelectedExam(created);
      loadExams();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function openMarksDialog(exam: any) {
    setSelectedExam(exam);
    if (exam.subjects[0]) {
      setActiveExamSubjectId(String(exam.subjects[0].examination_subject_id));
    }
    const stRes = await apiFetch<{ items: StudentRecord[] }>(
      `/students?class_id=${exam.class_id}&page_size=200`
    );
    setClassStudents(stRes.items);
    const initial: Record<number, { val: string; absent: boolean }> = {};
    stRes.items.forEach((s) => {
      initial[s.id] = { val: "", absent: false };
    });
    setMarkInputs(initial);
    setMarksOpen(true);
  }

  async function submitMarks(e: React.FormEvent) {
    e.preventDefault();
    if (!activeExamSubjectId) return;
    try {
      const entries = classStudents
        .filter((s) => markInputs[s.id]?.absent || markInputs[s.id]?.val !== "")
        .map((s) => ({
          student_id: s.id,
          is_absent: markInputs[s.id]?.absent || false,
          marks_obtained: markInputs[s.id]?.absent ? null : Number(markInputs[s.id]?.val),
        }));
      if (entries.length === 0) {
        toast("Enter marks for at least one student.", "error");
        return;
      }
      await apiFetch("/examinations/marks", {
        method: "POST",
        body: JSON.stringify({
          examination_subject_id: Number(activeExamSubjectId),
          entries,
        }),
      });
      toast("Marks saved and rankings recalculated.");
      setMarksOpen(false);
      if (selectedExam) loadPerformance(selectedExam.id);
    } catch (err: any) {
      toast(err.message || "Failed to submit marks", "error");
    }
  }

  const formSubjects = subjects.filter((s) => String(s.class_id) === form.class_id);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Examinations, Marks &amp; Digital Report Cards
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Weekly, Chapter, Unit, Prelim &amp; Board Prep exams with rankings, toppers, and print-ready PDF report cards (ICSE / SSC / CBSE / HSC).
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" /> Create Examination
        </Button>
      </div>

      {/* Exam selector strip */}
      <div className="grid md:grid-cols-3 gap-3">
        {exams.map((ex) => (
          <Card
            key={ex.id}
            onClick={() => {
              setSelectedExam(ex);
              setTemplateChoice(ex.board_template || "SSC");
            }}
            className={`cursor-pointer transition-all p-4 ${
              selectedExam?.id === ex.id
                ? "ring-2 ring-tealbrand-500 border-tealbrand-500"
                : "hover:border-navy-400"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-semibold text-navy-900 dark:text-white text-sm">{ex.name}</p>
                <p className="text-xs text-slate-500 mt-0.5">{ex.class_name}</p>
              </div>
              <Badge variant="teal">{ex.board_template}</Badge>
            </div>
            <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
              <span>{ex.category}</span>
              <Button
                size="sm"
                variant="outline"
                onClick={(e) => {
                  e.stopPropagation();
                  openMarksDialog(ex);
                }}
              >
                Enter Marks
              </Button>
            </div>
          </Card>
        ))}
      </div>

      {/* Performance Analytics & Report Card Download */}
      {perfData && (
        <div className="space-y-5">
          <div className="grid lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-7">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <BarChart3 className="h-5 w-5 text-tealbrand-600" />
                  Subject-Wise Averages — {perfData.exam.name}
                </CardTitle>
                <Badge variant="navy">Class Avg: {perfData.class_average_percentage}%</Badge>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={perfData.subject_analytics}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="subject_name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="average_percentage" name="Avg %" fill="#0D9488" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Award className="h-5 w-5 text-tealbrand-600" />
                  Subject Toppers &amp; Focus Areas
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {perfData.subject_analytics.map((s: any) => (
                  <div
                    key={s.subject_id}
                    className="flex items-center justify-between rounded-lg border border-slate-100 dark:border-navy-800 p-3 text-sm"
                  >
                    <div>
                      <p className="font-semibold text-navy-900 dark:text-white">{s.subject_name}</p>
                      <p className="text-xs text-slate-500">
                        Topper: {s.topper_name || "—"} ({s.topper_marks ?? 0}/{s.max_marks})
                      </p>
                    </div>
                    <Badge variant={s.is_weak_subject ? "danger" : "teal"}>
                      {s.average_percentage}% avg
                    </Badge>
                  </div>
                ))}
                {perfData.weak_subjects?.length > 0 && (
                  <div className="rounded-lg bg-red-50 dark:bg-red-950/40 p-3 text-xs text-red-700 dark:text-red-300 flex items-center gap-2">
                    <TrendingDown className="h-4 w-4 shrink-0" />
                    Weak subjects (&lt;60% avg): {perfData.weak_subjects.join(", ")}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Class Rankings &amp; Official PDF Report Cards</CardTitle>
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-500">Report Template:</span>
                <Select
                  value={templateChoice}
                  onChange={(e) => setTemplateChoice(e.target.value)}
                  className="h-8 w-28 text-xs"
                >
                  <option value="SSC">SSC</option>
                  <option value="HSC">HSC</option>
                  <option value="CBSE">CBSE</option>
                  <option value="ICSE">ICSE</option>
                </Select>
              </div>
            </CardHeader>
            <CardContent className="p-0 overflow-x-auto">
              {perfData.rankings.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    title="No marks recorded yet"
                    description="Click 'Enter Marks' on the examination card above to record student scores."
                  />
                </div>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                      <th className="py-3 px-4">Rank</th>
                      <th className="py-3 px-4">Student</th>
                      <th className="py-3 px-4">Total</th>
                      <th className="py-3 px-4">Percentage</th>
                      <th className="py-3 px-4">Grade</th>
                      <th className="py-3 px-4">Result</th>
                      <th className="py-3 px-4 text-right">PDF Report Card</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                    {perfData.rankings.map((r: any) => (
                      <tr key={r.student_id}>
                        <td className="py-3 px-4 font-bold text-navy-900 dark:text-tealbrand-300">
                          #{r.rank}
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-navy-900 dark:text-white">{r.student_name}</div>
                          <div className="text-xs font-mono text-slate-500">{r.student_code}</div>
                        </td>
                        <td className="py-3 px-4">
                          {r.total_obtained} / {r.total_max}
                        </td>
                        <td className="py-3 px-4 font-semibold">{r.percentage}%</td>
                        <td className="py-3 px-4">{r.grade}</td>
                        <td className="py-3 px-4">
                          <Badge variant={r.result_status === "PASS" ? "teal" : "danger"}>
                            {r.result_status}
                          </Badge>
                        </td>
                        <td className="py-3 px-4 text-right">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              apiDownload(
                                `/examinations/${perfData.exam.id}/report-card/${r.student_id}/pdf?board_template=${templateChoice}`,
                                `ReportCard_${r.student_code}_${templateChoice}.pdf`
                              )
                            }
                          >
                            <FileText className="h-3.5 w-3.5 text-tealbrand-600" />
                            Download {templateChoice} PDF
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Create Examination Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create New Examination"
        subtitle="Teachers can create assessments for their assigned classes and subjects."
      >
        <form onSubmit={handleCreateExam} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Examination Name *</Label>
              <Input
                required
                placeholder="e.g. Chapter Test 3 - Algebra"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
            <div>
              <Label>Category *</Label>
              <Select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
              >
                {EXAM_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Class *</Label>
              <Select
                value={form.class_id}
                onChange={(e) =>
                  setForm({ ...form, class_id: e.target.value, selected_subject_ids: [] })
                }
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Report Card Template *</Label>
              <Select
                value={form.board_template}
                onChange={(e) => setForm({ ...form, board_template: e.target.value })}
              >
                <option value="SSC">SSC (Maharashtra)</option>
                <option value="HSC">HSC (Maharashtra)</option>
                <option value="CBSE">CBSE</option>
                <option value="ICSE">ICSE</option>
              </Select>
            </div>
            <div>
              <Label>Start Date</Label>
              <Input
                type="date"
                value={form.start_date}
                onChange={(e) => setForm({ ...form, start_date: e.target.value })}
              />
            </div>
            <div>
              <Label>End Date</Label>
              <Input
                type="date"
                value={form.end_date}
                onChange={(e) => setForm({ ...form, end_date: e.target.value })}
              />
            </div>
            <div>
              <Label>Max Marks (Per Subject)</Label>
              <Input
                type="number"
                value={form.max_marks}
                onChange={(e) => setForm({ ...form, max_marks: Number(e.target.value) })}
              />
            </div>
            <div>
              <Label>Passing Marks</Label>
              <Input
                type="number"
                value={form.passing_marks}
                onChange={(e) => setForm({ ...form, passing_marks: Number(e.target.value) })}
              />
            </div>
          </div>

          <div>
            <Label>Select Subjects *</Label>
            <div className="grid sm:grid-cols-2 gap-2">
              {formSubjects.map((s) => {
                const checked = form.selected_subject_ids.includes(s.id);
                return (
                  <label
                    key={s.id}
                    className="flex items-center gap-2 rounded-lg border border-slate-200 dark:border-navy-700 p-2.5 text-xs cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          selected_subject_ids: e.target.checked
                            ? [...form.selected_subject_ids, s.id]
                            : form.selected_subject_ids.filter((x) => x !== s.id),
                        })
                      }
                      className="accent-tealbrand-600"
                    />
                    <span>{s.name}</span>
                  </label>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Create Exam
            </Button>
          </div>
        </form>
      </Modal>

      {/* Marks Entry Modal */}
      <Modal
        open={marksOpen}
        onClose={() => setMarksOpen(false)}
        title={`Enter Marks — ${selectedExam?.name || ""}`}
        subtitle="Teachers may only submit marks for their assigned subjects (enforced on server)."
      >
        <form onSubmit={submitMarks} className="space-y-4">
          <div>
            <Label>Subject</Label>
            <Select
              value={activeExamSubjectId}
              onChange={(e) => setActiveExamSubjectId(e.target.value)}
            >
              {(selectedExam?.subjects || []).map((s: any) => (
                <option key={s.examination_subject_id} value={s.examination_subject_id}>
                  {s.subject_name} (Max {s.max_marks})
                </option>
              ))}
            </Select>
          </div>
          <div className="max-h-80 overflow-y-auto space-y-2 pr-1">
            {classStudents.map((st) => (
              <div
                key={st.id}
                className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-navy-700 p-2.5 text-sm"
              >
                <div>
                  <p className="font-medium text-navy-900 dark:text-white">{st.full_name}</p>
                  <p className="text-xs font-mono text-slate-500">{st.student_code}</p>
                </div>
                <div className="flex items-center gap-2">
                  <label className="text-xs flex items-center gap-1 text-slate-500">
                    <input
                      type="checkbox"
                      checked={markInputs[st.id]?.absent || false}
                      onChange={(e) =>
                        setMarkInputs((prev) => ({
                          ...prev,
                          [st.id]: { val: "", absent: e.target.checked },
                        }))
                      }
                    />
                    AB
                  </label>
                  <Input
                    type="number"
                    step="0.5"
                    min="0"
                    placeholder="Marks"
                    disabled={markInputs[st.id]?.absent}
                    value={markInputs[st.id]?.val || ""}
                    onChange={(e) =>
                      setMarkInputs((prev) => ({
                        ...prev,
                        [st.id]: { val: e.target.value, absent: false },
                      }))
                    }
                    className="w-24 h-8"
                  />
                </div>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setMarksOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal">
              <Save className="h-4 w-4" /> Save Marks
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
