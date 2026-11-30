export type PresenceStatus = 'pending' | 'approved' | 'rejected';

export interface SubjectMember {
  id: number;
  registration: string;
  full_name: string;
  avatar: string;
  course: string;
  turn: string;
}

export interface SubjectSummary {
  id: number;
  name: string;
  professors: SubjectMember[];
  students_count: number;
}

export interface SubjectDetail {
  id: number;
  name: string;
  created_at: string;
  updated_at: string;
  professors: SubjectMember[];
  students: SubjectMember[];
}

export interface AttendanceEntry {
  user_id: number;
  registration: string;
  full_name: string;
  avatar: string;
  present: boolean;
  status: PresenceStatus | null;
  presence_id: number | null;
  presence: string | null;
  room: string | null;
}

export interface SubjectAttendance {
  subject_id: number;
  subject_name: string;
  day: string;
  present_count: number;
  pending_count: number;
  total_students: number;
  students: AttendanceEntry[];
}

export interface PresenceRecord {
  id: number;
  subject_id: number;
  subject_name: string;
  presence: string;
  room: string;
  status: PresenceStatus;
  reviewed_by: number | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface SubjectAbsences {
  subject_id: number;
  subject_name: string;
  total_absences: number;
  absences: string[];
}

export interface AttendanceSummary {
  user_id: number;
  registration: string;
  professor: boolean;
  present_today: boolean;
  total_absences: number;
  subjects: SubjectAbsences[];
  presences: PresenceRecord[];
}

export interface UserListItem {
  id: number;
  registration: string;
  full_name: string;
  avatar: string;
  course: string;
  turn: string;
  professor: boolean;
}
