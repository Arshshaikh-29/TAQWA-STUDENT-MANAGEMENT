"use client";

import React from "react";
import {
  Award,
  Bell,
  BookOpen,
  Calendar,
  CalendarCheck,
  IndianRupee,
  LayoutDashboard,
} from "lucide-react";
import { NavItem, PortalShell } from "@/components/layout/PortalShell";

const STUDENT_NAV: NavItem[] = [
  { href: "/student", label: "My Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
  { href: "/student/attendance", label: "My Attendance", icon: <CalendarCheck className="h-4 w-4" /> },
  { href: "/student/results", label: "Results & Report Cards", icon: <Award className="h-4 w-4" /> },
  { href: "/student/homework", label: "Homework & Notes", icon: <BookOpen className="h-4 w-4" /> },
  { href: "/student/timetable", label: "Class Timetable", icon: <Calendar className="h-4 w-4" /> },
  { href: "/student/fees", label: "Fees & Receipts", icon: <IndianRupee className="h-4 w-4" /> },
  { href: "/student/notifications", label: "Announcements", icon: <Bell className="h-4 w-4" /> },
];

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalShell portalTitle="Student Portal" allowedRoles={["student"]} navItems={STUDENT_NAV}>
      {children}
    </PortalShell>
  );
}
