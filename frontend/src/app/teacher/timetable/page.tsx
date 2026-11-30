"use client";

import React, { useCallback, useEffect, useState } from "react";
import { TimetableModule } from "@/components/modules/TimetableModule";
import { apiFetch } from "@/lib/api";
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
  Textarea,
  useToast,
} from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";

export default function TeacherTimetableAndLeavesPage() {
  const { toast } = useToast();
  const [leaves, setLeaves] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date().toISOString().slice(0, 10),
    reason: "",
  });

  const loadLeaves = useCallback(() => {
    apiFetch<any[]>("/teachers/leaves/list").then(setLeaves).catch(() => {});
  }, []);

  useEffect(() => {
    loadLeaves();
  }, [loadLeaves]);

  return (
    <div className="space-y-6">
      <TimetableModule canManage={false} />

      <Card>
        <CardHeader>
          <CardTitle>My Leave Requests</CardTitle>
          <Button size="sm" variant="teal" onClick={() => setOpen(true)}>
            Request Leave
          </Button>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {leaves.length === 0 ? (
            <p className="text-xs text-slate-500">No leave requests submitted.</p>
          ) : (
            leaves.map((l) => (
              <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 dark:border-navy-700 p-3 text-sm">
                <div>
                  <p className="font-medium text-navy-900 dark:text-white">
                    {formatDate(l.start_date)} to {formatDate(l.end_date)}
                  </p>
                  <p className="text-xs text-slate-500">{l.reason}</p>
                </div>
                <Badge variant={l.status === "Approved" ? "teal" : l.status === "Rejected" ? "danger" : "navy"}>
                  {l.status}
                </Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="Submit Leave Request">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await apiFetch("/teachers/leaves", { method: "POST", body: JSON.stringify(form) });
              toast("Leave request sent to administration.");
              setOpen(false);
              setForm((f) => ({ ...f, reason: "" }));
              loadLeaves();
            } catch (err: any) {
              toast(err.message, "error");
            }
          }}
          className="space-y-3"
        >
          <div className="grid sm:grid-cols-2 gap-3">
            <div><Label>Start Date</Label><Input type="date" required value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} /></div>
            <div><Label>End Date</Label><Input type="date" required value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} /></div>
          </div>
          <div><Label>Reason *</Label><Textarea required value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary">Submit Leave</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
