"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CalendarCheck,
  CheckCircle2,
  Copy,
  Edit3,
  ExternalLink,
  MapPin,
  MessageSquare,
  Save,
  ShieldAlert,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Batch, SchoolClass, Subject } from "@/types";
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

export function AttendanceModule({ role }: { role: "admin" | "teacher" }) {
  const { toast } = useToast();
  const [tab, setTab] = useState<"mark" | "defaulters" | "whatsapp" | "gps">("mark");

  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);

  const [classId, setClassId] = useState("");
  const [batchId, setBatchId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [attDate, setAttDate] = useState(new Date().toISOString().slice(0, 10));

  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const [defaulters, setDefaulters] = useState<any[]>([]);
  const [threshold, setThreshold] = useState(75);
  const [waMessages, setWaMessages] = useState<any[]>([]);
  const [teacherLogs, setTeacherLogs] = useState<any[]>([]);
  const [gpsStatus, setGpsStatus] = useState<any>(null);

  const [correctModal, setCorrectModal] = useState<any>(null);
  const [correctStatus, setCorrectStatus] = useState("Present");
  const [correctReason, setCorrectReason] = useState("");

  // Post-save Attendance Result & WhatsApp Dispatch Popup Modal
  const [resultPopup, setResultPopup] = useState<{
    open: boolean;
    date: string;
    className: string;
    present: number;
    absent: number;
    late: number;
    leave: number;
    total: number;
    absentMessages: any[];
    sentIds: number[];
  } | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<SchoolClass[]>("/academics/classes"),
      apiFetch<Batch[]>("/academics/batches"),
      apiFetch<Subject[]>("/academics/subjects"),
    ])
      .then(([cls, bts, sbs]) => {
        setClasses(cls);
        setBatches(bts);
        setSubjects(sbs);
        if (cls[0]) setClassId(String(cls[0].id));
      })
      .catch(() => {});
  }, []);

  const loadDaily = useCallback(async () => {
    if (!classId) return;
    setLoading(true);
    try {
      const qs = new URLSearchParams({ class_id: classId, attendance_date: attDate });
      if (batchId) qs.set("batch_id", batchId);
      if (subjectId) qs.set("subject_id", subjectId);
      const data = await apiFetch<{ students: any[] }>(`/attendance/class-daily?${qs.toString()}`);
      setRows(
        data.students.map((s) => ({
          ...s,
          status: s.status === "Unmarked" ? "Present" : s.status,
          already_marked: s.status !== "Unmarked",
        }))
      );
    } catch (e: any) {
      toast(e.message || "Unable to load attendance sheet", "error");
    } finally {
      setLoading(false);
    }
  }, [classId, batchId, subjectId, attDate, toast]);

  const loadDefaulters = useCallback(async () => {
    try {
      const qs = classId ? `?class_id=${classId}` : "";
      const res = await apiFetch<{ threshold: number; defaulters: any[] }>(
        `/attendance/defaulters${qs}`
      );
      setThreshold(res.threshold);
      setDefaulters(res.defaulters);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [classId, toast]);

  const loadWhatsApp = useCallback(async () => {
    if (!classId) return;
    try {
      const res = await apiFetch<{ items: any[] }>(
        `/attendance/absent-whatsapp?class_id=${classId}&attendance_date=${attDate}`
      );
      setWaMessages(res.items);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [classId, attDate, toast]);

  const loadTeacherLogs = useCallback(async () => {
    try {
      const logs = await apiFetch<any[]>("/attendance/teacher/logs");
      setTeacherLogs(logs);
    } catch {}
  }, []);

  useEffect(() => {
    if (tab === "mark") loadDaily();
    if (tab === "defaulters") loadDefaulters();
    if (tab === "whatsapp") loadWhatsApp();
    if (tab === "gps") loadTeacherLogs();
  }, [tab, loadDaily, loadDefaulters, loadWhatsApp, loadTeacherLogs]);

  async function saveAttendance() {
    if (!classId || rows.length === 0) return;
    setSaving(true);
    try {
      await apiFetch("/attendance/mark", {
        method: "POST",
        body: JSON.stringify({
          class_id: Number(classId),
          batch_id: batchId ? Number(batchId) : null,
          subject_id: subjectId ? Number(subjectId) : null,
          attendance_date: attDate,
          entries: rows.map((r) => ({
            student_id: r.student_id,
            status: r.status,
            remarks: r.remarks || null,
          })),
        }),
      });
      toast("Attendance saved! Preparing WhatsApp notification popup...");

      // Compute attendance result summary & load ready-to-send WhatsApp messages for absent students
      const presentCnt = rows.filter((r) => r.status === "Present").length;
      const absentCnt = rows.filter((r) => r.status === "Absent").length;
      const lateCnt = rows.filter((r) => r.status === "Late").length;
      const leaveCnt = rows.filter((r) => r.status === "Leave").length;
      const clsObj = classes.find((c) => String(c.id) === classId);

      let absentMsgs: any[] = [];
      try {
        const waRes = await apiFetch<{ items: any[] }>(
          `/attendance/absent-whatsapp?class_id=${classId}&attendance_date=${attDate}`
        );
        absentMsgs = waRes.items || [];
        setWaMessages(absentMsgs);
      } catch {
        absentMsgs = [];
      }

      setResultPopup({
        open: true,
        date: attDate,
        className: clsObj?.name || `Class #${classId}`,
        present: presentCnt,
        absent: absentCnt,
        late: lateCnt,
        leave: leaveCnt,
        total: rows.length,
        absentMessages: absentMsgs,
        sentIds: [],
      });

      loadDaily();
    } catch (e: any) {
      toast(e.message || "Failed to save attendance", "error");
    } finally {
      setSaving(false);
    }
  }

  async function submitCorrection(e: React.FormEvent) {
    e.preventDefault();
    if (!correctModal?.attendance_id) return;
    try {
      await apiFetch(`/attendance/${correctModal.attendance_id}/correct`, {
        method: "PATCH",
        body: JSON.stringify({
          status: correctStatus,
          correction_reason: correctReason,
        }),
      });
      toast("Attendance correction applied and audit logged.");
      setCorrectModal(null);
      setCorrectReason("");
      loadDaily();
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  async function triggerGpsCheckIn() {
    if (!navigator.geolocation) {
      toast("Browser geolocation unavailable on this device.", "error");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const res = await apiFetch("/attendance/teacher/check-in", {
            method: "POST",
            body: JSON.stringify({
              latitude: pos.coords.latitude,
              longitude: pos.coords.longitude,
              accuracy_meters: pos.coords.accuracy || 20,
              client_timestamp: new Date().toISOString(),
            }),
          });
          setGpsStatus(res);
          toast(
            res.geofence_verified
              ? `GPS Check-In Verified (${res.distance_meters}m from institute)`
              : `Recorded outside geofence (${res.distance_meters}m away)`,
            res.geofence_verified ? "success" : "info"
          );
          loadTeacherLogs();
        } catch (err: any) {
          toast(err.message, "error");
        }
      },
      () => toast("Location permission denied. Enable GPS to verify check-in.", "error"),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }

  const classBatches = batches.filter((b) => String(b.class_id) === classId);
  const classSubjects = subjects.filter((s) => String(s.class_id) === classId);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Attendance Management
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Teacher-marked student attendance (no student phones needed), defaulter tracking &amp; GPS faculty verification.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["mark", "Mark Attendance"],
              ["defaulters", "Defaulters (<75%)"],
              ["whatsapp", "Absent WhatsApp"],
              ["gps", role === "teacher" ? "GPS Check-In" : "Faculty GPS Logs"],
            ] as const
          ).map(([id, label]) => (
            <Button
              key={id}
              size="sm"
              variant={tab === id ? "primary" : "outline"}
              onClick={() => setTab(id)}
            >
              {label}
            </Button>
          ))}
        </div>
      </div>

      {/* Filters for Mark & WhatsApp */}
      {(tab === "mark" || tab === "whatsapp") && (
        <Card>
          <CardContent className="p-4 grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <Label>Class</Label>
              <Select
                value={classId}
                onChange={(e) => {
                  setClassId(e.target.value);
                  setBatchId("");
                  setSubjectId("");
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
              <Label>Batch (Optional)</Label>
              <Select value={batchId} onChange={(e) => setBatchId(e.target.value)}>
                <option value="">All Batches</option>
                {classBatches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Subject (Optional)</Label>
              <Select value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
                <option value="">General Daily Attendance</option>
                {classSubjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Date</Label>
              <Input type="date" value={attDate} onChange={(e) => setAttDate(e.target.value)} />
            </div>
          </CardContent>
        </Card>
      )}

      {/* TAB 1: MARK ATTENDANCE */}
      {tab === "mark" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CalendarCheck className="h-5 w-5 text-tealbrand-600" />
              Class Attendance Sheet ({rows.length} Students)
            </CardTitle>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setRows((r) => r.map((x) => ({ ...x, status: "Present" })))}
              >
                Mark All Present
              </Button>
              <Button variant="teal" size="sm" onClick={saveAttendance} disabled={saving || rows.length === 0}>
                <Save className="h-4 w-4" /> {saving ? "Saving..." : "Save Attendance"}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {loading ? (
              <div className="p-5 space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : rows.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  title="No students found in this selection"
                  description="Choose another class or batch to mark daily attendance."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-[11px] font-semibold uppercase text-slate-500">
                      <th className="py-3 px-4">Student</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 hidden sm:table-cell">Remarks</th>
                      <th className="py-3 px-4 text-right">Correction</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                    {rows.map((r, idx) => (
                      <tr key={r.student_id}>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-navy-900 dark:text-white">{r.full_name}</div>
                          <div className="text-xs font-mono text-slate-500">{r.student_code}</div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex flex-wrap gap-1.5">
                            {["Present", "Absent", "Late", "Leave"].map((st) => (
                              <button
                                key={st}
                                type="button"
                                onClick={() =>
                                  setRows((prev) =>
                                    prev.map((item, i) => (i === idx ? { ...item, status: st } : item))
                                  )
                                }
                                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition-colors border ${
                                  r.status === st
                                    ? st === "Present"
                                      ? "bg-tealbrand-600 text-white border-tealbrand-600"
                                      : st === "Absent"
                                      ? "bg-red-600 text-white border-red-600"
                                      : "bg-navy-800 text-white border-navy-800"
                                    : "bg-white dark:bg-navy-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-navy-700 hover:bg-slate-100"
                                }`}
                              >
                                {st}
                              </button>
                            ))}
                          </div>
                        </td>
                        <td className="py-3 px-4 hidden sm:table-cell">
                          <Input
                            placeholder="Optional note..."
                            value={r.remarks || ""}
                            onChange={(e) =>
                              setRows((prev) =>
                                prev.map((item, i) =>
                                  i === idx ? { ...item, remarks: e.target.value } : item
                                )
                              )
                            }
                            className="h-8 text-xs"
                          />
                        </td>
                        <td className="py-3 px-4 text-right">
                          {r.attendance_id && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setCorrectModal(r);
                                setCorrectStatus(r.status);
                              }}
                            >
                              <Edit3 className="h-3.5 w-3.5" /> Correct
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* TAB 2: DEFAULTERS */}
      {tab === "defaulters" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-red-600" />
              Low Attendance Alerts (Below {threshold}%)
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {defaulters.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={<CheckCircle2 className="h-6 w-6 text-tealbrand-600" />}
                  title="No attendance defaulters"
                  description={`All students are currently meeting the ${threshold}% attendance guideline.`}
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                      <th className="py-3 px-4">Student</th>
                      <th className="py-3 px-4">Class</th>
                      <th className="py-3 px-4">Attendance %</th>
                      <th className="py-3 px-4">Absent Days</th>
                      <th className="py-3 px-4">Guardian Contact</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                    {defaulters.map((d) => (
                      <tr key={d.student_id}>
                        <td className="py-3 px-4 font-semibold text-navy-900 dark:text-white">
                          {d.full_name}{" "}
                          <span className="text-xs font-mono text-slate-500">({d.student_code})</span>
                        </td>
                        <td className="py-3 px-4">{d.class_name}</td>
                        <td className="py-3 px-4">
                          <Badge variant="danger">{d.attendance_percentage}%</Badge>
                        </td>
                        <td className="py-3 px-4">
                          {d.absent_days} / {d.total_days}
                        </td>
                        <td className="py-3 px-4">
                          {d.guardian_name} ({d.guardian_phone})
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* TAB 3: ABSENT WHATSAPP GENERATOR */}
      {tab === "whatsapp" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MessageSquare className="h-5 w-5 text-tealbrand-600" />
              Absent Student WhatsApp Notices ({attDate})
            </CardTitle>
            <Badge variant="info">Manual Review • No Unauthorized Auto-Send</Badge>
          </CardHeader>
          <CardContent className="space-y-3">
            {waMessages.length === 0 ? (
              <EmptyState
                title="No absent students on this date"
                description="Mark absent students first to generate polite parent absence notifications."
              />
            ) : (
              waMessages.map((m) => (
                <div
                  key={m.student_id}
                  className="rounded-xl border border-slate-200 dark:border-navy-700 p-4 space-y-2 bg-slate-50/70 dark:bg-navy-900/40"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-navy-900 dark:text-white">{m.student_name}</p>
                      <p className="text-xs text-slate-500">
                        Guardian: {m.guardian_name} • {m.guardian_phone}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          navigator.clipboard.writeText(m.message_text);
                          toast("Message copied to clipboard.");
                        }}
                      >
                        <Copy className="h-3.5 w-3.5" /> Copy
                      </Button>
                      <a
                        href={m.whatsapp_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-md bg-tealbrand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-tealbrand-700"
                      >
                        <ExternalLink className="h-3.5 w-3.5" /> Open WhatsApp
                      </a>
                    </div>
                  </div>
                  <p className="text-xs text-slate-700 dark:text-slate-300 whitespace-pre-line bg-white dark:bg-[#0D1E36] p-3 rounded-lg border border-slate-200 dark:border-navy-800">
                    {m.message_text}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {/* TAB 4: TEACHER GPS GEOFENCE CHECK-IN & LOGS */}
      {tab === "gps" && (
        <div className="space-y-4">
          {role === "teacher" && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <MapPin className="h-5 w-5 text-tealbrand-600" />
                  Institute Geofence Check-In (Tanwar Nagar, Mumbra)
                </CardTitle>
                <div className="flex gap-2">
                  <Button variant="teal" size="sm" onClick={triggerGpsCheckIn}>
                    <MapPin className="h-4 w-4" /> Verify Location &amp; Check In
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={async () => {
                      try {
                        await apiFetch("/attendance/teacher/check-out", { method: "POST" });
                        toast("Checked out for today.");
                        loadTeacherLogs();
                      } catch (e: any) {
                        toast(e.message, "error");
                      }
                    }}
                  >
                    Check Out
                  </Button>
                </div>
              </CardHeader>
              {gpsStatus && (
                <CardContent className="text-sm flex flex-wrap gap-3 items-center">
                  <Badge variant={gpsStatus.geofence_verified ? "teal" : "danger"}>
                    {gpsStatus.geofence_verified ? "Geofence Verified" : "Unverified / Outside Radius"}
                  </Badge>
                  <span className="text-slate-600 dark:text-slate-300">
                    Distance from Taqwa Education Hub: <b>{gpsStatus.distance_meters}m</b> (Allowed: {gpsStatus.geofence_radius_meters}m)
                  </span>
                  {gpsStatus.flagged_suspicious && (
                    <Badge variant="danger">
                      <ShieldAlert className="h-3.5 w-3.5 mr-1" /> Flagged: {gpsStatus.suspicious_reason}
                    </Badge>
                  )}
                </CardContent>
              )}
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Faculty GPS Check-In Audit Log</CardTitle>
            </CardHeader>
            <CardContent className="p-0 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                    <th className="py-3 px-4">Teacher</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4">Distance (m)</th>
                    <th className="py-3 px-4">Verification</th>
                    <th className="py-3 px-4">Flags</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                  {teacherLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="py-3 px-4 font-medium">{l.teacher_name}</td>
                      <td className="py-3 px-4">{l.attendance_date}</td>
                      <td className="py-3 px-4">{l.distance_from_institute_meters ?? "—"} m</td>
                      <td className="py-3 px-4">
                        <Badge variant={l.geofence_verified ? "teal" : "danger"}>
                          {l.geofence_verified ? "Verified Inside Geofence" : l.status}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 text-xs text-slate-500">
                        {l.suspicious_reason || "Clean"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Post-Save Attendance Result & WhatsApp Dispatch Popup */}
      <Modal
        open={!!resultPopup?.open}
        onClose={() => setResultPopup(null)}
        title="Attendance Saved — WhatsApp Notification Ready"
        subtitle={
          resultPopup
            ? `${resultPopup.className} • Date: ${resultPopup.date}`
            : ""
        }
        maxWidth="max-w-3xl"
      >
        {resultPopup && (
          <div className="space-y-4">
            {/* Summary Strip */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
              <div className="rounded-xl bg-tealbrand-50 dark:bg-tealbrand-950/40 border border-tealbrand-200 dark:border-tealbrand-800 p-3">
                <p className="text-[11px] font-semibold uppercase text-tealbrand-700 dark:text-tealbrand-300">Present</p>
                <p className="text-xl font-bold text-navy-900 dark:text-white">{resultPopup.present}</p>
              </div>
              <div className="rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 p-3">
                <p className="text-[11px] font-semibold uppercase text-red-700 dark:text-red-300">Absent</p>
                <p className="text-xl font-bold text-red-700 dark:text-red-300">{resultPopup.absent}</p>
              </div>
              <div className="rounded-xl bg-slate-100 dark:bg-navy-900/60 border border-slate-200 dark:border-navy-700 p-3">
                <p className="text-[11px] font-semibold uppercase text-slate-600 dark:text-slate-300">Late</p>
                <p className="text-xl font-bold text-navy-900 dark:text-white">{resultPopup.late}</p>
              </div>
              <div className="rounded-xl bg-slate-100 dark:bg-navy-900/60 border border-slate-200 dark:border-navy-700 p-3">
                <p className="text-[11px] font-semibold uppercase text-slate-600 dark:text-slate-300">Leave</p>
                <p className="text-xl font-bold text-navy-900 dark:text-white">{resultPopup.leave}</p>
              </div>
            </div>

            {/* Daily Summary Copy/WhatsApp Bar */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/50 p-3 text-xs">
              <span className="text-slate-700 dark:text-slate-300 font-medium">
                Share class attendance summary on institute WhatsApp group:
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    const summaryText =
                      `Taqwa Education Hub — Attendance Report\n` +
                      `Class: ${resultPopup.className}\n` +
                      `Date: ${resultPopup.date}\n` +
                      `Total: ${resultPopup.total} | Present: ${resultPopup.present} | Absent: ${resultPopup.absent} | Late: ${resultPopup.late} | Leave: ${resultPopup.leave}`;
                    navigator.clipboard.writeText(summaryText);
                    toast("Class attendance summary copied for WhatsApp.");
                  }}
                >
                  <Copy className="h-3.5 w-3.5" /> Copy Summary
                </Button>
                <a
                  href={`https://wa.me/?text=${encodeURIComponent(
                    `Taqwa Education Hub — Attendance Report\nClass: ${resultPopup.className}\nDate: ${resultPopup.date}\nTotal: ${resultPopup.total} | Present: ${resultPopup.present} | Absent: ${resultPopup.absent} | Late: ${resultPopup.late} | Leave: ${resultPopup.leave}`
                  )}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-md bg-navy-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-navy-700"
                >
                  <ExternalLink className="h-3.5 w-3.5" /> Share Summary on WhatsApp
                </a>
              </div>
            </div>

            {/* Absent Student Parent WhatsApp Messages */}
            {resultPopup.absentMessages.length === 0 ? (
              <div className="rounded-xl border border-tealbrand-200 dark:border-tealbrand-800 bg-tealbrand-50/60 dark:bg-tealbrand-950/30 p-4 text-center space-y-1">
                <CheckCircle2 className="h-6 w-6 text-tealbrand-600 mx-auto" />
                <p className="text-sm font-semibold text-navy-900 dark:text-white">
                  100% Attendance — No Absent Students!
                </p>
                <p className="text-xs text-slate-500">
                  No parent absence messages need to be sent for {resultPopup.date}.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-navy-900 dark:text-white flex items-center gap-1.5">
                    <MessageSquare className="h-4 w-4 text-tealbrand-600" />
                    Absent Students — Send Parent WhatsApp Alerts ({resultPopup.absentMessages.length})
                  </h4>
                  <Badge variant="info">
                    Sent: {resultPopup.sentIds.length} / {resultPopup.absentMessages.length}
                  </Badge>
                </div>

                <div className="max-h-72 overflow-y-auto space-y-2.5 pr-1">
                  {resultPopup.absentMessages.map((m, idx) => {
                    const isSent = resultPopup.sentIds.includes(m.student_id);
                    const digits = String(m.guardian_phone || "").replace(/\D/g, "");
                    const waPhone = digits.length === 10 ? `91${digits}` : digits;
                    const liveUrl = `https://wa.me/${waPhone}?text=${encodeURIComponent(m.message_text)}`;
                    return (
                      <div
                        key={m.student_id}
                        className="rounded-xl border border-slate-200 dark:border-navy-700 p-3.5 space-y-2 bg-white dark:bg-navy-900/60"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-navy-900 dark:text-white flex items-center gap-2">
                              {m.student_name}
                              {isSent && <Badge variant="teal">Opened in WhatsApp</Badge>}
                            </p>
                            <p className="text-xs text-slate-500">
                              Parent: {m.guardian_name} • {m.guardian_phone}
                            </p>
                          </div>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                navigator.clipboard.writeText(m.message_text);
                                toast(`Copied message for ${m.student_name}.`);
                              }}
                            >
                              <Copy className="h-3.5 w-3.5" /> Copy
                            </Button>
                            <a
                              href={liveUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              onClick={() =>
                                setResultPopup((prev) =>
                                  prev && !prev.sentIds.includes(m.student_id)
                                    ? { ...prev, sentIds: [...prev.sentIds, m.student_id] }
                                    : prev
                                )
                              }
                              className="inline-flex items-center gap-1.5 rounded-md bg-tealbrand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-tealbrand-700"
                            >
                              <ExternalLink className="h-3.5 w-3.5" /> Send in WhatsApp
                            </a>
                          </div>
                        </div>
                        <Textarea
                          className="text-xs min-h-[68px]"
                          value={m.message_text}
                          onChange={(e) => {
                            const updatedText = e.target.value;
                            setResultPopup((prev) =>
                              prev
                                ? {
                                    ...prev,
                                    absentMessages: prev.absentMessages.map((item, i) =>
                                      i === idx ? { ...item, message_text: updatedText } : item
                                    ),
                                  }
                                : prev
                            );
                          }}
                        />
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="flex justify-end pt-2 border-t border-slate-100 dark:border-navy-800">
              <Button variant="primary" size="sm" onClick={() => setResultPopup(null)}>
                Done
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Attendance Correction Modal */}
      <Modal
        open={!!correctModal}
        onClose={() => setCorrectModal(null)}
        title="Authorized Attendance Correction"
        subtitle={`Student: ${correctModal?.full_name || ""} • Every correction is recorded in Audit Logs.`}
      >
        <form onSubmit={submitCorrection} className="space-y-4">
          <div>
            <Label>Updated Status</Label>
            <Select value={correctStatus} onChange={(e) => setCorrectStatus(e.target.value)}>
              <option value="Present">Present</option>
              <option value="Absent">Absent</option>
              <option value="Late">Late</option>
              <option value="Leave">Leave</option>
            </Select>
          </div>
          <div>
            <Label>Reason for Correction (Mandatory) *</Label>
            <Textarea
              required
              minLength={4}
              placeholder="Explain why this attendance record is being modified..."
              value={correctReason}
              onChange={(e) => setCorrectReason(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCorrectModal(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Apply Audited Correction
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
