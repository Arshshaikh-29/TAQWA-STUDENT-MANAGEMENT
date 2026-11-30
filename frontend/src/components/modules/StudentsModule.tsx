"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowUpRight,
  Download,
  FileSpreadsheet,
  Plus,
  Search,
  Upload,
  UserCheck,
  UserX,
  Users,
} from "lucide-react";
import { apiDownload, apiFetch, apiUploadPrivateFile } from "@/lib/api";
import { AcademicYear, Batch, SchoolClass, StudentRecord } from "@/types";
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
  Skeleton,
  Textarea,
  useToast,
} from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";

export function StudentsModule({ isAdmin = true }: { isAdmin?: boolean }) {
  const { toast } = useToast();
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);

  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [boardFilter, setBoardFilter] = useState("");
  const [sortBy, setSortBy] = useState("created_at");

  const [createOpen, setCreateOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [promoteOpen, setPromoteOpen] = useState(false);
  const [selectedStudent, setSelectedStudent] = useState<StudentRecord | null>(null);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    full_name: "",
    date_of_birth: "2011-05-15",
    gender: "Male",
    class_id: "",
    batch_id: "",
    academic_year_id: "",
    board: "Maharashtra State Board",
    phone: "",
    email: "",
    guardian_name: "",
    guardian_phone: "",
    guardian_relation: "Father",
    address: "Tanwar Nagar, Mumbra, Maharashtra",
    admission_date: new Date().toISOString().slice(0, 10),
    previous_school: "",
    previous_percentage: "",
    create_portal_account: false,
    portal_password: "",
  });

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importClassId, setImportClassId] = useState("");
  const [promoteTargetClass, setPromoteTargetClass] = useState("");
  const [promoteTargetYear, setPromoteTargetYear] = useState("");

  const loadMeta = useCallback(async () => {
    try {
      const [cls, bts, yrs] = await Promise.all([
        apiFetch<SchoolClass[]>("/academics/classes"),
        apiFetch<Batch[]>("/academics/batches"),
        apiFetch<AcademicYear[]>("/academics/academic-years"),
      ]);
      setClasses(cls);
      setBatches(bts);
      setYears(yrs);
      const currYr = yrs.find((y) => y.is_current) || yrs[0];
      if (cls[0] && currYr) {
        setForm((f) => ({
          ...f,
          class_id: f.class_id || String(cls[0].id),
          board: f.class_id ? f.board : cls[0].board,
          academic_year_id: f.academic_year_id || String(currYr.id),
        }));
        setImportClassId((prev) => prev || String(cls[0].id));
        setPromoteTargetClass((prev) => prev || String(cls[0].id));
        setPromoteTargetYear((prev) => prev || String(currYr.id));
      }
    } catch (e: any) {
      toast(e.message || "Failed to load academic metadata", "error");
    }
  }, [toast]);

  const loadStudents = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "20",
        sort_by: sortBy,
        sort_dir: sortBy === "full_name" ? "asc" : "desc",
      });
      if (search.trim()) params.set("search", search.trim());
      if (classFilter) params.set("class_id", classFilter);
      if (boardFilter) params.set("board", boardFilter);
      const res = await apiFetch<{ items: StudentRecord[]; total: number }>(
        `/students?${params.toString()}`
      );
      setStudents(res.items);
      setTotal(res.total);
    } catch (e: any) {
      toast(e.message || "Unable to fetch students", "error");
    } finally {
      setLoading(false);
    }
  }, [page, search, classFilter, boardFilter, sortBy, toast]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    const t = setTimeout(() => loadStudents(), 180);
    return () => clearTimeout(t);
  }, [loadStudents]);

  async function handleCreateStudent(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await apiFetch("/students", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          class_id: Number(form.class_id),
          batch_id: form.batch_id ? Number(form.batch_id) : null,
          academic_year_id: Number(form.academic_year_id),
          email: form.email || null,
          phone: form.phone || null,
          portal_password: form.create_portal_account ? form.portal_password : null,
        }),
      });
      toast("Student registered successfully with unique ID.");
      setCreateOpen(false);
      setForm((f) => ({ ...f, full_name: "", guardian_name: "", guardian_phone: "", email: "", portal_password: "" }));
      loadStudents();
    } catch (err: any) {
      toast(err.message || "Registration failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCsvImport(e: React.FormEvent) {
    e.preventDefault();
    if (!csvFile || !importClassId || !years[0]) return;
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const currYr = years.find((y) => y.is_current) || years[0];
      const res = await apiFetch<{ created: number; skipped: any[] }>(
        `/students/import-csv?class_id=${importClassId}&academic_year_id=${currYr.id}`,
        { method: "POST", body: fd }
      );
      toast(`Imported ${res.created} student(s). Skipped: ${res.skipped.length}.`);
      setImportOpen(false);
      setCsvFile(null);
      loadStudents();
    } catch (err: any) {
      toast(err.message || "Import failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handlePromote(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedIds.length) return;
    setSubmitting(true);
    try {
      const res = await apiFetch<{ promoted_count: number }>("/students/promote", {
        method: "POST",
        body: JSON.stringify({
          student_ids: selectedIds,
          target_academic_year_id: Number(promoteTargetYear),
          target_class_id: Number(promoteTargetClass),
        }),
      });
      toast(`Promoted ${res.promoted_count} student(s).`);
      setSelectedIds([]);
      setPromoteOpen(false);
      loadStudents();
    } catch (err: any) {
      toast(err.message || "Promotion failed", "error");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(st: StudentRecord) {
    try {
      await apiFetch(`/students/${st.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !st.is_active }),
      });
      toast(`Student ${st.is_active ? "deactivated" : "reactivated"}.`);
      loadStudents();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handlePhotoUpload(st: StudentRecord, file: File) {
    try {
      await apiUploadPrivateFile(file, "student_photo", { scopeStudentId: st.id });
      toast("Student photograph uploaded securely.");
      loadStudents();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  const availableBatches = batches.filter((b) => String(b.class_id) === form.class_id);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Student Management
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {total} student record(s) across Maharashtra State Board, CBSE &amp; ICSE (Std 5th–12th)
          </p>
        </div>

        {isAdmin && (
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => apiDownload("/students/export?format=csv", "taqwa_students.csv")}
            >
              <Download className="h-4 w-4" /> CSV
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => apiDownload("/students/export?format=xlsx", "taqwa_students.xlsx")}
            >
              <FileSpreadsheet className="h-4 w-4" /> Excel
            </Button>
            <Button variant="outline" size="sm" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" /> Import CSV
            </Button>
            {selectedIds.length > 0 && (
              <Button variant="teal" size="sm" onClick={() => setPromoteOpen(true)}>
                <ArrowUpRight className="h-4 w-4" /> Promote ({selectedIds.length})
              </Button>
            )}
            <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" /> Register Student
            </Button>
          </div>
        )}
      </div>

      {isAdmin && classes.length === 0 && (
        <Card className="p-4 border-tealbrand-300 dark:border-tealbrand-800 bg-tealbrand-50/60 dark:bg-navy-900/70 flex flex-wrap items-center justify-between gap-3">
          <div className="text-xs text-navy-900 dark:text-slate-200">
            <b>Step 1:</b> Create at least one Class (Std 5th–12th) under <b>Classes &amp; Subjects</b> before registering students.
          </div>
          <a
            href="/admin/academics"
            className="inline-flex items-center rounded-lg bg-tealbrand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-tealbrand-700"
          >
            Go to Classes &amp; Subjects
          </a>
        </Card>
      )}

      {/* Filter Bar */}
      <Card>
        <CardContent className="p-4 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
            <Input
              placeholder="Search name, ID, guardian..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
          </div>
          <Select
            value={classFilter}
            onChange={(e) => {
              setClassFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Classes</option>
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Select
            value={boardFilter}
            onChange={(e) => {
              setBoardFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Boards</option>
            <option value="Maharashtra State Board">Maharashtra State Board</option>
            <option value="CBSE">CBSE</option>
            <option value="ICSE">ICSE</option>
          </Select>
          <Select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
            <option value="created_at">Sort: Newest Registered</option>
            <option value="full_name">Sort: Name (A–Z)</option>
            <option value="student_code">Sort: Student ID</option>
            <option value="admission_date">Sort: Admission Date</option>
          </Select>
        </CardContent>
      </Card>

      {/* Students Table */}
      <Card>
        <CardContent className="p-0">
          {loading ? (
            <div className="p-5 space-y-3">
              {[1, 2, 3, 4].map((i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : students.length === 0 ? (
            <div className="p-6">
              <EmptyState
                icon={<Users className="h-6 w-6" />}
                title="No students match your filters"
                description="Register a new admission or adjust your search criteria."
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {isAdmin && <th className="py-3 px-4 w-10"></th>}
                    <th className="py-3 px-4">Student</th>
                    <th className="py-3 px-4">Class &amp; Batch</th>
                    <th className="py-3 px-4 hidden md:table-cell">Board</th>
                    <th className="py-3 px-4 hidden sm:table-cell">Guardian &amp; Contact</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800 text-sm">
                  {students.map((st) => (
                    <tr
                      key={st.id}
                      className="hover:bg-slate-50/80 dark:hover:bg-navy-800/40 transition-colors"
                    >
                      {isAdmin && (
                        <td className="py-3 px-4">
                          <input
                            type="checkbox"
                            checked={selectedIds.includes(st.id)}
                            onChange={(e) =>
                              setSelectedIds((prev) =>
                                e.target.checked
                                  ? [...prev, st.id]
                                  : prev.filter((x) => x !== st.id)
                              )
                            }
                            className="h-4 w-4 rounded border-slate-300 accent-tealbrand-600"
                          />
                        </td>
                      )}
                      <td className="py-3 px-4">
                        <div className="font-semibold text-navy-900 dark:text-white">
                          {st.full_name}
                        </div>
                        <div className="text-xs font-mono text-tealbrand-700 dark:text-tealbrand-400">
                          {st.student_code}
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="text-slate-800 dark:text-slate-200 font-medium">
                          {st.class_name || `Class #${st.class_id}`}
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {st.batch_name || "General Batch"}
                        </div>
                      </td>
                      <td className="py-3 px-4 hidden md:table-cell">
                        <Badge variant="navy">{st.board}</Badge>
                      </td>
                      <td className="py-3 px-4 hidden sm:table-cell">
                        <div className="text-slate-800 dark:text-slate-200">{st.guardian_name}</div>
                        <div className="text-xs text-slate-500">{st.guardian_phone}</div>
                      </td>
                      <td className="py-3 px-4">
                        <Badge variant={st.is_active ? "teal" : "danger"}>
                          {st.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-right space-x-1 whitespace-nowrap">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setSelectedStudent(st)}
                        >
                          Profile
                        </Button>
                        {isAdmin && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleToggleActive(st)}
                            title={st.is_active ? "Deactivate" : "Reactivate"}
                          >
                            {st.is_active ? (
                              <UserX className="h-4 w-4 text-red-600" />
                            ) : (
                              <UserCheck className="h-4 w-4 text-tealbrand-600" />
                            )}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination */}
          {total > 20 && (
            <div className="flex items-center justify-between border-t border-slate-100 dark:border-navy-800 px-5 py-3 text-xs">
              <span className="text-slate-500">
                Page {page} of {Math.ceil(total / 20)}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page * 20 >= total}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Register Student Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Register New Student"
        subtitle="Unique student ID (TEH-YYYY-XXXX) is generated automatically with duplicate protection."
      >
        <form onSubmit={handleCreateStudent} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Full Name *</Label>
              <Input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              />
            </div>
            <div>
              <Label>Date of Birth *</Label>
              <Input
                type="date"
                required
                value={form.date_of_birth}
                onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
              />
            </div>
            <div>
              <Label>Gender *</Label>
              <Select
                value={form.gender}
                onChange={(e) => setForm({ ...form, gender: e.target.value })}
              >
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </Select>
            </div>
            <div>
              <Label>Admission Date *</Label>
              <Input
                type="date"
                required
                value={form.admission_date}
                onChange={(e) => setForm({ ...form, admission_date: e.target.value })}
              />
            </div>
            <div>
              <Label>Class &amp; Division *</Label>
              <Select
                required
                value={form.class_id}
                onChange={(e) => {
                  const cl = classes.find((x) => String(x.id) === e.target.value);
                  setForm({
                    ...form,
                    class_id: e.target.value,
                    batch_id: "",
                    board: cl ? cl.board : form.board,
                  });
                }}
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Batch</Label>
              <Select
                value={form.batch_id}
                onChange={(e) => setForm({ ...form, batch_id: e.target.value })}
              >
                <option value="">General / Unassigned</option>
                {availableBatches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} ({b.timing})
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Board *</Label>
              <Select
                value={form.board}
                onChange={(e) => setForm({ ...form, board: e.target.value })}
              >
                <option value="Maharashtra State Board">Maharashtra State Board</option>
                <option value="CBSE">CBSE</option>
                <option value="ICSE">ICSE</option>
              </Select>
            </div>
            <div>
              <Label>Academic Year *</Label>
              <Select
                value={form.academic_year_id}
                onChange={(e) => setForm({ ...form, academic_year_id: e.target.value })}
              >
                {years.map((y) => (
                  <option key={y.id} value={y.id}>
                    {y.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Guardian Name *</Label>
              <Input
                required
                value={form.guardian_name}
                onChange={(e) => setForm({ ...form, guardian_name: e.target.value })}
              />
            </div>
            <div>
              <Label>Guardian Phone *</Label>
              <Input
                required
                value={form.guardian_phone}
                onChange={(e) => setForm({ ...form, guardian_phone: e.target.value })}
              />
            </div>
            <div>
              <Label>Previous School</Label>
              <Input
                value={form.previous_school}
                onChange={(e) => setForm({ ...form, previous_school: e.target.value })}
              />
            </div>
            <div>
              <Label>Previous Percentage / Grade</Label>
              <Input
                placeholder="e.g. 84%"
                value={form.previous_percentage}
                onChange={(e) => setForm({ ...form, previous_percentage: e.target.value })}
              />
            </div>
          </div>

          <div>
            <Label>Residential Address *</Label>
            <Textarea
              required
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
            />
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-navy-700 p-4 space-y-3 bg-slate-50/70 dark:bg-navy-900/40">
            <label className="flex items-center gap-2 text-xs font-semibold text-navy-900 dark:text-white cursor-pointer">
              <input
                type="checkbox"
                checked={form.create_portal_account}
                onChange={(e) =>
                  setForm({ ...form, create_portal_account: e.target.checked })
                }
                className="accent-tealbrand-600 h-4 w-4"
              />
              Create Student Portal Login Account
            </label>
            {form.create_portal_account && (
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <Label>Student Gmail / Email *</Label>
                  <Input
                    type="email"
                    required
                    placeholder="student@gmail.com"
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Temporary Strong Password *</Label>
                  <Input
                    type="password"
                    required
                    placeholder="Min 8 chars, A-z, 0-9, symbol"
                    value={form.portal_password}
                    onChange={(e) => setForm({ ...form, portal_password: e.target.value })}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={submitting}>
              {submitting ? "Registering..." : "Complete Registration"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* CSV Import Modal */}
      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Bulk Import Students via CSV"
        subtitle="Columns: full_name, date_of_birth (YYYY-MM-DD), gender, guardian_name, guardian_phone, address, previous_school"
      >
        <form onSubmit={handleCsvImport} className="space-y-4">
          <div>
            <Label>Target Class</Label>
            <Select
              value={importClassId}
              onChange={(e) => setImportClassId(e.target.value)}
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>CSV File</Label>
            <Input
              type="file"
              accept=".csv"
              required
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setImportOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal" disabled={submitting}>
              {submitting ? "Importing..." : "Import CSV"}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Promote Modal */}
      <Modal
        open={promoteOpen}
        onClose={() => setPromoteOpen(false)}
        title={`Promote ${selectedIds.length} Selected Student(s)`}
        subtitle="Moves selected students to the next class & academic year while archiving prior enrollment history."
      >
        <form onSubmit={handlePromote} className="space-y-4">
          <div>
            <Label>Target Academic Year</Label>
            <Select
              value={promoteTargetYear}
              onChange={(e) => setPromoteTargetYear(e.target.value)}
            >
              {years.map((y) => (
                <option key={y.id} value={y.id}>
                  {y.name}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label>Target Class</Label>
            <Select
              value={promoteTargetClass}
              onChange={(e) => setPromoteTargetClass(e.target.value)}
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setPromoteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal" disabled={submitting}>
              Confirm Promotion
            </Button>
          </div>
        </form>
      </Modal>

      {/* Student Profile Modal */}
      <Modal
        open={!!selectedStudent}
        onClose={() => setSelectedStudent(null)}
        title={selectedStudent?.full_name || "Student Profile"}
        subtitle={
          selectedStudent
            ? `${selectedStudent.student_code} • ${selectedStudent.class_name || ""} • ${selectedStudent.board}`
            : ""
        }
      >
        {selectedStudent && (
          <div className="space-y-4 text-sm">
            <div className="grid sm:grid-cols-2 gap-3 rounded-xl bg-slate-50 dark:bg-navy-900/50 p-4 border border-slate-200 dark:border-navy-700">
              <div>
                <p className="text-xs text-slate-500">Date of Birth / Gender</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {formatDate(selectedStudent.date_of_birth)} ({selectedStudent.gender})
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Admission Date</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {formatDate(selectedStudent.admission_date)}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Guardian</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {selectedStudent.guardian_name} ({selectedStudent.guardian_relation})
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Guardian Phone</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {selectedStudent.guardian_phone}
                </p>
              </div>
              <div className="sm:col-span-2">
                <p className="text-xs text-slate-500">Address</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {selectedStudent.address}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Previous School</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {selectedStudent.previous_school || "—"} ({selectedStudent.previous_percentage || "N/A"})
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Portal Email</p>
                <p className="font-medium text-navy-900 dark:text-white">
                  {selectedStudent.email || "No portal account"}
                </p>
              </div>
            </div>

            {isAdmin && (
              <div className="rounded-xl border border-slate-200 dark:border-navy-700 p-4">
                <Label>Upload Student Photograph (Private Encrypted Vault)</Label>
                <Input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handlePhotoUpload(selectedStudent, f);
                  }}
                />
                {selectedStudent.photo_file_id && (
                  <p className="text-xs text-tealbrand-600 mt-1.5">
                    Photo on file (UUID: {selectedStudent.photo_file_id.slice(0, 8)}...) — embedded automatically in PDF Report Cards.
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
