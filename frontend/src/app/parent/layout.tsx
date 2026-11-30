"use client";

import React from "react";
import {
  Award,
  Bell,
  CalendarClock,
  IndianRupee,
  LayoutDashboard,
} from "lucide-react";
import { NavItem, PortalShell } from "@/components/layout/PortalShell";

const PARENT_NAV: NavItem[] = [
  { href: "/parent", label: "Child Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
  { href: "/parent/academics", label: "Attendance, Marks & HW", icon: <Award className="h-4 w-4" /> },
  { href: "/parent/fees", label: "Fees & Receipts", icon: <IndianRupee className="h-4 w-4" /> },
  { href: "/parent/meetings", label: "Parent Meetings", icon: <CalendarClock className="h-4 w-4" /> },
  { href: "/parent/notifications", label: "Notifications", icon: <Bell className="h-4 w-4" /> },
];

export default function ParentLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalShell portalTitle="Parent Portal" allowedRoles={["parent"]} navItems={PARENT_NAV}>
      {children}
    </PortalShell>
  );
}
