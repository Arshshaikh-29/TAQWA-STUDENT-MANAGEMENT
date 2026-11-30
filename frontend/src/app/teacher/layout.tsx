"use client";

import React from "react";
import {
  Activity,
  Bell,
  BookOpen,
  Calendar,
  CalendarCheck,
  CalendarClock,
  FileSpreadsheet,
  GraduationCap,
  LayoutDashboard,
} from "lucide-react";
import { NavItem, PortalShell } from "@/components/layout/PortalShell";

const TEACHER_NAV: NavItem[] = [
  { href: "/teacher", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { href: "/teacher/students", label: "My Students", icon: <GraduationCap className="h-4 w-4" /> },
  { href: "/teacher/attendance", label: "Attendance & GPS", icon: <CalendarCheck className="h-4 w-4" /> },
  { href: "/teacher/exams", label: "Exams & Marks", icon: <FileSpreadsheet className="h-4 w-4" /> },
  { href: "/teacher/homework", label: "Homework & Notes", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/teacher/timetable", label: "Timetable & Leaves", icon: <Calendar className="h-4 w-4" /> },
  { href: "/teacher/rca", label: "RCA & Remarks", icon: <Activity className="h-4 w-4" /> },
  { href: "/teacher/meetings", label: "Parent Meetings", icon: <CalendarClock className="h-4 w-4" /> },
  { href: "/teacher/notifications", label: "Notifications", icon: <Bell className="h-4 w-4" /> },
];

export default function TeacherLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalShell
      portalTitle="Faculty Portal"
      allowedRoles={["teacher"]}
      navItems={TEACHER_NAV}
    >
      {children}
    </PortalShell>
  );
}
