"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Download,
  FileUp,
  Plus,
  Send,
} from "lucide-react";
import { apiDownload, apiFetch, apiUploadPrivateFile } from "@/lib/api";
import { SchoolClass, Subject } from "@/types";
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

export function HomeworkModule({
  role,
  studentId,
}: {
  role: "admin" | "teacher" | "student" | "parent";
  studentId?: number;
}) {
  const { toast } = useToast();
  const canCreate = role === "admin" || role === "teacher";
  const [tab, setTab] = useState<"homework" | "materials">("homework");

  const [homework, setHomework] = useState<any[]>([]);
  const [materials, setMaterials] = useState<any[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);

  const [createHwOpen, setCreateHwOpen] = useState(false);
  const [createMatOpen, setCreateMatOpen] = useState(false);
  const [submitModal, setSubmitModal] = useState<any>(null);
  const [subsModal, setSubsModal] = useState<any>(null);
  const [submissions, setSubmissions] = useState<any[]>([]);

  const [hwForm, setHwForm] = useState({
    title: "",
    description: "",
    chapter_name: "",
    class_id: "",
    subject_id: "",
    due_date: new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10),
    is_important_questions: false,
  });
  const [hwFile, setHwFile] = useState<File | null>(null);

  const [matForm, setMatForm] = useState({
    title: "",
    category: "Notes",
    chapter_name: "",
    description: "",
    class_id: "",
    subject_id: "",
  });
  const [matFile, setMatFile] = useState<File | null>(null);

  const [subText, setSubText] = useState("");
  const [subFile, setSubFile] = useState<File | null>(null);

  const loadData = useCallback(async () => {
    try {
      const qs = studentId ? `?student_id=${studentId}` : "";
      const [hws, mats] = await Promise.all([
        apiFetch<any[]>(`/homework${qs}`),
        apiFetch<any[]>("/homework/materials"),
      ]);
      setHomework(hws);
      setMaterials(mats);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [studentId, toast]);

  useEffect(() => {
    loadData();
    if (canCreate) {
      Promise.all([
        apiFetch<SchoolClass[]>("/academics/classes"),
        apiFetch<Subject[]>("/academics/subjects"),
      ]).then(([cls, sbs]) => {
        setClasses(cls);
        setSubjects(sbs);
        if (cls[0]) {
          setHwForm((f) => ({ ...f, class_id: String(cls[0].id) }));
          setMatForm((f) => ({ ...f, class_id: String(cls[0].id) }));
        }
      });
    }
  }, [canCreate, loadData]);

  async function handleCreateHomework(e: React.FormEvent) {
    e.preventDefault();
    try {
      let attachmentId: string | null = null;
      if (hwFile) {
        const up = await apiUploadPrivateFile(hwFile, "homework", {
          scopeClassId: Number(hwForm.class_id),
        });
        attachmentId = up.file_uuid;
      }
      await apiFetch("/homework", {
        method: "POST",
        body: JSON.stringify({
          ...hwForm,
          class_id: Number(hwForm.class_id),
          subject_id: Number(hwForm.subject_id),
          attachment_file_id: attachmentId,
        }),
      });
      toast("Homework assigned and students notified.");
      setCreateHwOpen(false);
      setHwFile(null);
      setHwForm((f) => ({ ...f, title: "", description: "", chapter_name: "" }));
      loadData();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handleCreateMaterial(e: React.FormEvent) {
    e.preventDefault();
    try {
      let fileId: string | null = null;
      if (matFile) {
        const up = await apiUploadPrivateFile(matFile, "study_material", {
          scopeClassId: Number(matForm.class_id),
        });
        fileId = up.file_uuid;
      }
      await apiFetch("/homework/materials", {
        method: "POST",
        body: JSON.stringify({
          ...matForm,
          class_id: Number(matForm.class_id),
          subject_id: Number(matForm.subject_id),
          file_id: fileId,
        }),
      });
      toast("Study material published securely.");
      setCreateMatOpen(false);
      setMatFile(null);
      setMatForm((f) => ({ ...f, title: "", description: "", chapter_name: "" }));
      loadData();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handleStudentSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!submitModal) return;
    try {
      let fileId: string | null = null;
      if (subFile) {
        const up = await apiUploadPrivateFile(subFile, "submission");
        fileId = up.file_uuid;
      }
      await apiFetch(`/homework/${submitModal.id}/submit`, {
        method: "POST",
        body: JSON.stringify({ submission_text: subText, attachment_file_id: fileId }),
      });
      toast("Assignment submitted!");
      setSubmitModal(null);
      setSubText("");
      setSubFile(null);
      loadData();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function openSubmissions(hw: any) {
    setSubsModal(hw);
    try {
      const list = await apiFetch<any[]>(`/homework/${hw.id}/submissions`);
      setSubmissions(list);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  async function markChecked(subId: number) {
    try {
      await apiFetch(`/homework/submissions/${subId}/review`, {
        method: "PATCH",
        body: JSON.stringify({ status: "Checked", teacher_feedback: "Reviewed & verified by faculty." }),
      });
      toast("Submission marked as Checked.");
      if (subsModal) openSubmissions(subsModal);
      loadData();
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Homework &amp; Study Materials
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Chapter-wise assignments, important board questions, private PDF notes &amp; submission tracking.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={tab === "homework" ? "primary" : "outline"}
            onClick={() => setTab("homework")}
          >
            Homework ({homework.length})
          </Button>
          <Button
            size="sm"
            variant={tab === "materials" ? "primary" : "outline"}
            onClick={() => setTab("materials")}
          >
            Study Materials ({materials.length})
          </Button>
          {canCreate && (
            <>
              <Button size="sm" variant="teal" onClick={() => setCreateHwOpen(true)}>
                <Plus className="h-4 w-4" /> Assign Homework
              </Button>
              <Button size="sm" variant="outline" onClick={() => setCreateMatOpen(true)}>
                <FileUp className="h-4 w-4" /> Upload Material
              </Button>
            </>
          )}
        </div>
      </div>

      {tab === "homework" && (
        <div className="grid md:grid-cols-2 gap-4">
          {homework.length === 0 ? (
            <Card className="p-6 md:col-span-2">
              <EmptyState
                icon={<BookOpen className="h-6 w-6" />}
                title="No homework assigned"
                description="Assignments posted by faculty will appear here with deadlines."
              />
            </Card>
          ) : (
            homework.map((hw) => (
              <Card key={hw.id} className="p-5 flex flex-col justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-navy-900 dark:text-white">{hw.title}</h3>
                      <p className="text-xs text-slate-500">
                        {hw.subject_name} • {hw.class_name}
                        {hw.chapter_name ? ` • ${hw.chapter_name}` : ""}
                      </p>
                    </div>
                    <Badge variant={hw.is_important_questions ? "navy" : "teal"}>
                      Due {formatDate(hw.due_date)}
                    </Badge>
                  </div>
                  <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
                    {hw.description}
                  </p>
                  <p className="text-xs text-slate-400">Assigned by {hw.teacher_name}</p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 dark:border-navy-800 pt-3">
                  <div className="flex items-center gap-2">
                    {hw.attachment_file_id && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          apiDownload(`/files/${hw.attachment_file_id}`, `homework_${hw.id}.pdf`)
                        }
                      >
                        <Download className="h-3.5 w-3.5" /> Attachment
                      </Button>
                    )}
                    {role === "student" && hw.my_submission && (
                      <Badge variant={hw.my_submission.status === "Checked" ? "teal" : "info"}>
                        {hw.my_submission.status}
                      </Badge>
                    )}
                    {role === "parent" && (
                      <Badge variant={hw.my_submission ? "teal" : "neutral"}>
                        {hw.my_submission ? hw.my_submission.status : "Not Submitted"}
                      </Badge>
                    )}
                  </div>

                  {canCreate && (
                    <Button size="sm" variant="outline" onClick={() => openSubmissions(hw)}>
                      Submissions ({hw.submissions_count})
                    </Button>
                  )}
                  {role === "student" && hw.allow_submission && (
                    <Button
                      size="sm"
                      variant="teal"
                      onClick={() => {
                        setSubmitModal(hw);
                        setSubText(hw.my_submission?.submission_text || "");
                      }}
                    >
                      <Send className="h-3.5 w-3.5" />{" "}
                      {hw.my_submission ? "Update Submission" : "Submit Work"}
                    </Button>
                  )}
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === "materials" && (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {materials.length === 0 ? (
            <Card className="p-6 md:col-span-3">
              <EmptyState
                title="No study materials yet"
                description="Notes, formula sheets, and board question papers will appear here."
              />
            </Card>
          ) : (
            materials.map((m) => (
              <Card key={m.id} className="p-5 flex flex-col justify-between gap-3">
                <div className="space-y-1.5">
                  <Badge variant="navy">{m.category}</Badge>
                  <h3 className="font-semibold text-navy-900 dark:text-white pt-1">{m.title}</h3>
                  <p className="text-xs text-slate-500">
                    {m.subject_name} • {m.class_name}
                  </p>
                  {m.description && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 pt-1">
                      {m.description}
                    </p>
                  )}
                </div>
                <div className="flex items-center justify-between pt-3 border-t border-slate-100 dark:border-navy-800 text-xs">
                  <span className="text-slate-400">{formatDate(m.created_at)}</span>
                  {m.file_id ? (
                    <Button
                      size="sm"
                      variant="teal"
                      onClick={() => apiDownload(`/files/${m.file_id}`, `${m.title}.pdf`)}
                    >
                      <Download className="h-3.5 w-3.5" /> Download
                    </Button>
                  ) : (
                    <Badge variant="neutral">Text Note</Badge>
                  )}
                </div>
              </Card>
            ))
          )}
        </div>
      )}

      {/* Assign Homework Modal */}
      <Modal open={createHwOpen} onClose={() => setCreateHwOpen(false)} title="Assign Homework">
        <form onSubmit={handleCreateHomework} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Class *</Label>
              <Select
                value={hwForm.class_id}
                onChange={(e) => setHwForm({ ...hwForm, class_id: e.target.value, subject_id: "" })}
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Subject *</Label>
              <Select
                required
                value={hwForm.subject_id}
                onChange={(e) => setHwForm({ ...hwForm, subject_id: e.target.value })}
              >
                <option value="">Select subject</option>
                {subjects
                  .filter((s) => String(s.class_id) === hwForm.class_id)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
              </Select>
            </div>
            <div>
              <Label>Title *</Label>
              <Input
                required
                value={hwForm.title}
                onChange={(e) => setHwForm({ ...hwForm, title: e.target.value })}
              />
            </div>
            <div>
              <Label>Due Date *</Label>
              <Input
                type="date"
                required
                value={hwForm.due_date}
                onChange={(e) => setHwForm({ ...hwForm, due_date: e.target.value })}
              />
            </div>
          </div>
          <div>
            <Label>Chapter Name</Label>
            <Input
              value={hwForm.chapter_name}
              onChange={(e) => setHwForm({ ...hwForm, chapter_name: e.target.value })}
            />
          </div>
          <div>
            <Label>Instructions *</Label>
            <Textarea
              required
              value={hwForm.description}
              onChange={(e) => setHwForm({ ...hwForm, description: e.target.value })}
            />
          </div>
          <div>
            <Label>Optional Attachment (PDF / Image, max 10MB)</Label>
            <Input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.webp"
              onChange={(e) => setHwFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateHwOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Publish Homework
            </Button>
          </div>
        </form>
      </Modal>

      {/* Upload Study Material Modal */}
      <Modal
        open={createMatOpen}
        onClose={() => setCreateMatOpen(false)}
        title="Upload Study Material / Question Paper"
      >
        <form onSubmit={handleCreateMaterial} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Class *</Label>
              <Select
                value={matForm.class_id}
                onChange={(e) => setMatForm({ ...matForm, class_id: e.target.value, subject_id: "" })}
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Subject *</Label>
              <Select
                required
                value={matForm.subject_id}
                onChange={(e) => setMatForm({ ...matForm, subject_id: e.target.value })}
              >
                <option value="">Select subject</option>
                {subjects
                  .filter((s) => String(s.class_id) === matForm.class_id)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
              </Select>
            </div>
            <div>
              <Label>Title *</Label>
              <Input
                required
                value={matForm.title}
                onChange={(e) => setMatForm({ ...matForm, title: e.target.value })}
              />
            </div>
            <div>
              <Label>Category *</Label>
              <Select
                value={matForm.category}
                onChange={(e) => setMatForm({ ...matForm, category: e.target.value })}
              >
                <option value="Notes">Notes</option>
                <option value="Question Paper">Question Paper</option>
                <option value="Important Questions">Important Questions</option>
                <option value="Formula Sheet">Formula Sheet</option>
                <option value="Reference">Reference</option>
              </Select>
            </div>
          </div>
          <div>
            <Label>Description</Label>
            <Textarea
              value={matForm.description}
              onChange={(e) => setMatForm({ ...matForm, description: e.target.value })}
            />
          </div>
          <div>
            <Label>PDF or Image File (Private Vault)</Label>
            <Input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.webp"
              onChange={(e) => setMatFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateMatOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal">
              Publish Material
            </Button>
          </div>
        </form>
      </Modal>

      {/* Student Submission Modal */}
      <Modal
        open={!!submitModal}
        onClose={() => setSubmitModal(null)}
        title={`Submit Assignment — ${submitModal?.title || ""}`}
      >
        <form onSubmit={handleStudentSubmit} className="space-y-3">
          <div>
            <Label>Answer Notes / Summary</Label>
            <Textarea
              required
              placeholder="Write your notes or summary of completed exercises..."
              value={subText}
              onChange={(e) => setSubText(e.target.value)}
            />
          </div>
          <div>
            <Label>Upload Work Photo or PDF (Optional)</Label>
            <Input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,.webp"
              onChange={(e) => setSubFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setSubmitModal(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal">
              Submit Homework
            </Button>
          </div>
        </form>
      </Modal>

      {/* Teacher Review Submissions Modal */}
      <Modal
        open={!!subsModal}
        onClose={() => setSubsModal(null)}
        title={`Submissions — ${subsModal?.title || ""}`}
      >
        <div className="space-y-2.5 text-sm">
          {submissions.map((s) => (
            <div
              key={s.student_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 dark:border-navy-700 p-3"
            >
              <div>
                <p className="font-semibold text-navy-900 dark:text-white">{s.student_name}</p>
                <p className="text-xs text-slate-500">{s.submission_text || "Not submitted yet"}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={s.status === "Checked" ? "teal" : s.status === "Pending" ? "neutral" : "info"}>
                  {s.status}
                </Badge>
                {s.submission_id && s.status !== "Checked" && (
                  <Button size="sm" variant="teal" onClick={() => markChecked(s.submission_id)}>
                    <CheckCircle2 className="h-3.5 w-3.5" /> Mark Checked
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
}
