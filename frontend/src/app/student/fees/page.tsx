"use client";
import { useAuth } from "@/lib/auth-context";
import { StudentFeesView } from "@/components/modules/StudentPersonalViews";

export default function StudentFeesPage() {
  const { user } = useAuth();
  if (!user?.student_id) return null;
  return <StudentFeesView studentId={user.student_id} />;
}
