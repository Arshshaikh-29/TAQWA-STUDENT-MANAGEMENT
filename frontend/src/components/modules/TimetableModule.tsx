"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Calendar, Clock, Plus, Trash2, UserCheck, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AcademicYear, SchoolClass, Subject } from "@/types";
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

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

export function TimetableModule({ canManage = false }: { canManage?: boolean }) {
  const { toast } = useToast();
  const [slots, setSlots] = useState<any[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [teachers, setTeachers] = useState<any[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [classFilter, setClassFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);

  const [form, setForm] = useState({
    academic_year_id: "",
    class_id: "",
    subject_id: "",
    teacher_id: "",
    day_of_week: 0,
    start_time: "08:00",
    end_time: "09:00",
    room: "Room 202-A",
  });

  const loadTimetable = useCallback(async () => {
    try {
      const qs = classFilter ? `?class_id=${classFilter}` : "";
      const data = await apiFetch<any[]>(`/timetable${qs}`);
      setSlots(data);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [classFilter, toast]);

  useEffect(() => {
    loadTimetable();
    if (canManage) {
      Promise.all([
        apiFetch<SchoolClass[]>("/academics/classes"),
        apiFetch<Subject[]>("/academics/subjects"),
        apiFetch<any[]>("/teachers"),
        apiFetch<AcademicYear[]>("/academics/academic-years"),
      ]).then(([cls, sbs, tchs, yrs]) => {
        setClasses(cls);
        setSubjects(sbs);
        setTeachers(tchs);
        setYears(yrs);
        const cy = yrs.find((y) => y.is_current) || yrs[0];
        setForm((f) => ({
          ...f,
          academic_year_id: cy ? String(cy.id) : "",
          class_id: cls[0] ? String(cls[0].id) : "",
          teacher_id: tchs[0] ? String(tchs[0].id) : "",
        }));
      });
    }
  }, [canManage, loadTimetable]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/timetable", {
        method: "POST",
        body: JSON.stringify({
          academic_year_id: Number(form.academic_year_id),
          class_id: Number(form.class_id),
          subject_id: Number(form.subject_id),
          teacher_id: Number(form.teacher_id),
          day_of_week: Number(form.day_of_week),
          start_time: `${form.start_time}:00`,
          end_time: `${form.end_time}:00`,
          room: form.room,
        }),
      });
      toast("Lecture scheduled without conflicts.");
      setCreateOpen(false);
      loadTimetable();
    } catch (err: any) {
      toast(err.message || "Schedule conflict detected", "error");
    }
  }

  async function cancelSlot(slot: any) {
    try {
      await apiFetch(`/timetable/${slot.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          is_cancelled: !slot.is_cancelled,
          cancellation_note: slot.is_cancelled ? null : "Cancelled by administration",
        }),
      });
      toast(slot.is_cancelled ? "Lecture restored." : "Lecture cancelled and class notified.");
      loadTimetable();
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  async function assignSubstitute(slotId: number, subId: number) {
    try {
      await apiFetch(`/timetable/${slotId}`, {
        method: "PATCH",
        body: JSON.stringify({ substitute_teacher_id: subId }),
      });
      toast("Substitute faculty assigned and students notified.");
      loadTimetable();
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  async function deleteSlot(slotId: number) {
    try {
      await apiFetch(`/timetable/${slotId}`, { method: "DELETE" });
      toast("Timetable slot deleted.");
      loadTimetable();
    } catch (e: any) {
      toast(e.message, "error");
    }
  }

  const classSubjects = subjects.filter((s) => String(s.class_id) === form.class_id);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Smart Weekly Timetable
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Automated teacher, room &amp; class overlap detection with substitute faculty allocation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canManage && classes.length > 0 && (
            <Select
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              className="w-48 h-9 text-xs"
            >
              <option value="">All Classes</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          )}
          {canManage && (
            <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" /> Schedule Lecture
            </Button>
          )}
        </div>
      </div>

      {slots.length === 0 ? (
        <Card className="p-6">
          <EmptyState
            icon={<Calendar className="h-6 w-6" />}
            title="No timetable slots scheduled"
            description="Lectures scheduled for your classes or batches will appear organized by day."
          />
        </Card>
      ) : (
        <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
          {DAYS.map((dayName, dayIdx) => {
            const daySlots = slots.filter((s) => s.day_of_week === dayIdx);
            return (
              <Card key={dayName}>
                <CardHeader className="py-3 bg-slate-50/80 dark:bg-navy-900/50 rounded-t-xl">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-tealbrand-600" />
                    {dayName}
                  </CardTitle>
                  <Badge variant="neutral">{daySlots.length} lecture(s)</Badge>
                </CardHeader>
                <CardContent className="p-3.5 space-y-2.5">
                  {daySlots.length === 0 ? (
                    <p className="text-xs text-slate-400 py-4 text-center">No lectures scheduled</p>
                  ) : (
                    daySlots.map((slot) => (
                      <div
                        key={slot.id}
                        className={`rounded-xl border p-3 text-xs space-y-1.5 ${
                          slot.is_cancelled
                            ? "border-red-200 dark:border-red-900 bg-red-50/50 dark:bg-red-950/30 opacity-80"
                            : "border-slate-200 dark:border-navy-700 bg-white dark:bg-navy-900/40"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-navy-900 dark:text-white text-sm">
                            {slot.subject_name}
                          </span>
                          <Badge variant={slot.is_cancelled ? "danger" : "teal"}>
                            {slot.is_cancelled ? "Cancelled" : slot.room}
                          </Badge>
                        </div>
                        <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                          <Clock className="h-3.5 w-3.5 text-tealbrand-600" />
                          {slot.start_time} – {slot.end_time} ({slot.duration_minutes} min)
                        </div>
                        <p className="text-slate-600 dark:text-slate-300">
                          {slot.class_name} • {slot.batch_name}
                        </p>
                        <p className="text-slate-500 dark:text-slate-400">
                          Faculty:{" "}
                          <span className="font-medium text-navy-800 dark:text-slate-200">
                            {slot.substitute_teacher_name
                              ? `${slot.substitute_teacher_name} (Substitute for ${slot.teacher_name})`
                              : slot.teacher_name}
                          </span>
                        </p>
                        {canManage && (
                          <div className="pt-2 border-t border-slate-100 dark:border-navy-800 flex flex-wrap items-center gap-1.5">
                            <Select
                              className="h-7 text-[11px] flex-1 min-w-[120px]"
                              value={slot.substitute_teacher_id || ""}
                              onChange={(e) => {
                                if (e.target.value) assignSubstitute(slot.id, Number(e.target.value));
                              }}
                            >
                              <option value="">Assign Substitute...</option>
                              {teachers
                                .filter((t) => t.id !== slot.teacher_id)
                                .map((t) => (
                                  <option key={t.id} value={t.id}>
                                    Sub: {t.full_name}
                                  </option>
                                ))}
                            </Select>
                            <Button
                              size="sm"
                              variant="outline"
                              className="h-7 px-2"
                              onClick={() => cancelSlot(slot)}
                              title="Cancel / Restore"
                            >
                              <XCircle className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 px-2 text-red-600"
                              onClick={() => deleteSlot(slot.id)}
                              title="Delete Slot"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Schedule Lecture Slot"
        subtitle="Automatically checks for Teacher, Room, and Class/Batch overlapping conflicts."
      >
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Class *</Label>
              <Select
                required
                value={form.class_id}
                onChange={(e) => setForm({ ...form, class_id: e.target.value, subject_id: "" })}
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
                value={form.subject_id}
                onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
              >
                <option value="">Select subject</option>
                {classSubjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Faculty *</Label>
              <Select
                required
                value={form.teacher_id}
                onChange={(e) => setForm({ ...form, teacher_id: e.target.value })}
              >
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.full_name} ({t.specialization})
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Day of Week *</Label>
              <Select
                value={form.day_of_week}
                onChange={(e) => setForm({ ...form, day_of_week: Number(e.target.value) })}
              >
                {DAYS.map((d, idx) => (
                  <option key={d} value={idx}>
                    {d}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Start Time *</Label>
              <Input
                type="time"
                required
                value={form.start_time}
                onChange={(e) => setForm({ ...form, start_time: e.target.value })}
              />
            </div>
            <div>
              <Label>End Time *</Label>
              <Input
                type="time"
                required
                value={form.end_time}
                onChange={(e) => setForm({ ...form, end_time: e.target.value })}
              />
            </div>
            <div className="sm:col-span-2">
              <Label>Room Allocation *</Label>
              <Input
                required
                value={form.room}
                onChange={(e) => setForm({ ...form, room: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Schedule Lecture
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
