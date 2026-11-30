"use client";
import { useAuth } from "@/lib/auth-context";
import { StudentResultsView } from "@/components/modules/StudentPersonalViews";

export default function StudentResultsPage() {
  const { user } = useAuth();
  if (!user?.student_id) return null;
  return <StudentResultsView studentId={user.student_id} />;
}
