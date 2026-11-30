"use client";
import { useAuth } from "@/lib/auth-context";
import { StudentOverviewPanel } from "@/components/modules/StudentPersonalViews";

export default function StudentDashboardPage() {
  const { user } = useAuth();
  if (!user?.student_id) return null;
  return <StudentOverviewPanel studentId={user.student_id} />;
}
