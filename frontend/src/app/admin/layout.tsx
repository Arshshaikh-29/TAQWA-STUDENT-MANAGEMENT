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
  IndianRupee,
  LayoutDashboard,
  Layers,
  Settings,
  UserCheck,
  UserPlus,
  Users,
} from "lucide-react";
import { NavItem, PortalShell } from "@/components/layout/PortalShell";

const ADMIN_NAV: NavItem[] = [
  { href: "/admin", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { href: "/admin/students", label: "Students", icon: <GraduationCap className="h-4 w-4" /> },
  { href: "/admin/teachers", label: "Teachers", icon: <UserCheck className="h-4 w-4" /> },
  { href: "/admin/parents", label: "Parents", icon: <Users className="h-4 w-4" /> },
  { href: "/admin/academics", label: "Classes & Subjects", icon: <Layers className="h-4 w-4" /> },
  { href: "/admin/attendance", label: "Attendance & GPS", icon: <CalendarCheck className="h-4 w-4" /> },
  { href: "/admin/timetable", label: "Timetable", icon: <Calendar className="h-4 w-4" /> },
  { href: "/admin/examinations", label: "Exams & Reports", icon: <FileSpreadsheet className="h-4 w-4" /> },
  { href: "/admin/homework", label: "Homework & Notes", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/admin/finance", label: "Fees & Finance", icon: <IndianRupee className="h-4 w-4" /> },
  { href: "/admin/rca", label: "RCA Analytics", icon: <Activity className="h-4 w-4" /> },
  { href: "/admin/crm", label: "Admission CRM", icon: <UserPlus className="h-4 w-4" /> },
  { href: "/admin/meetings", label: "Parent Meetings", icon: <CalendarClock className="h-4 w-4" /> },
  { href: "/admin/notifications", label: "Notifications", icon: <Bell className="h-4 w-4" /> },
  { href: "/admin/settings", label: "Settings & Audit", icon: <Settings className="h-4 w-4" /> },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalShell
      portalTitle="Administration Portal"
      allowedRoles={["super_admin", "admin"]}
      navItems={ADMIN_NAV}
    >
      {children}
    </PortalShell>
  );
}
