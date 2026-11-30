export type UserRole = "super_admin" | "admin" | "teacher" | "student" | "parent";

export interface UserMe {
  id: number;
  email: string;
  full_name: string;
  phone?: string | null;
  role: UserRole;
  is_active: boolean;
  must_change_password: boolean;
  permissions: string[];
  last_login_at?: string | null;
  teacher_id?: number | null;
  student_id?: number | null;
  parent_id?: number | null;
}

export interface AcademicYear {
  id: number;
  name: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
}

export interface SchoolClass {
  id: number;
  name: string;
  standard: number;
  board: string;
  division: string;
  is_active: boolean;
}

export interface Batch {
  id: number;
  class_id: number;
  name: string;
  timing: string;
  room?: string | null;
  capacity: number;
  is_active: boolean;
}

export interface Subject {
  id: number;
  class_id: number;
  name: string;
  code: string;
  max_marks: number;
  total_chapters: number;
  completed_chapters: number;
  is_active: boolean;
}

export interface StudentRecord {
  id: number;
  user_id?: number | null;
  student_code: string;
  full_name: string;
  date_of_birth: string;
  gender: string;
  class_id: number;
  class_name?: string | null;
  batch_id?: number | null;
  batch_name?: string | null;
  academic_year_id: number;
  board: string;
  phone?: string | null;
  email?: string | null;
  guardian_name: string;
  guardian_phone: string;
  guardian_relation: string;
  address: string;
  admission_date: string;
  previous_school?: string | null;
  previous_percentage?: string | null;
  photo_file_id?: string | null;
  document_file_ids: string[];
  is_active: boolean;
}
