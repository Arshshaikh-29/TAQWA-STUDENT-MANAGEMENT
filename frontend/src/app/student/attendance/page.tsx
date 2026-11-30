"use client";
import { useAuth } from "@/lib/auth-context";
import { StudentAttendanceView } from "@/components/modules/StudentPersonalViews";

export default function StudentAttendancePage() {
  const { user } = useAuth();
  if (!user?.student_id) return null;
  return <StudentAttendanceView studentId={user.student_id} />;
}
