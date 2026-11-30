import { Component, OnInit, ViewChild, computed, inject, signal } from '@angular/core';
import {
  MatCalendar,
  MatDatepickerModule,
  MatCalendarCellClassFunction,
} from '@angular/material/datepicker';
import { provideNativeDateAdapter } from '@angular/material/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { ApiService } from '../../services/api.service';
import {
  AttendanceRecord,
  StudentData,
  StudentProfile,
} from '../../models/student.model';
import { AttendanceSummary, PresenceStatus, SubjectSummary } from '../../models/subject.model';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [MatDatepickerModule],
  providers: [provideNativeDateAdapter()],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  private readonly apiService = inject(ApiService);
  private readonly router = inject(Router);

  @ViewChild(MatCalendar) calendar?: MatCalendar<Date>;

  readonly student = signal<StudentData | null>(null);
  readonly isCheckingIn = signal(false);
  readonly roomInput = signal('');
  readonly roomError = signal(false);
  readonly subjects = signal<SubjectSummary[]>([]);
  readonly selectedSubjectId = signal<number | null>(null);
  readonly subjectsCheckedToday = signal<Map<number, PresenceStatus>>(new Map());
  readonly checkInError = signal<string | null>(null);
  readonly selectedDate = signal<Date | null>(null);
  readonly loadError = signal<string | null>(null);

  readonly isOtherDaySelected = computed(() => {
    const date = this.selectedDate();
    return date !== null && !this.isSameDay(date, new Date());
  });

  readonly todayStatus = computed<PresenceStatus | null>(() => {
    const subjectId = this.selectedSubjectId();
    return subjectId === null ? null : (this.subjectsCheckedToday().get(subjectId) ?? null);
  });

  readonly subjectAttendance = computed<AttendanceRecord[]>(() => {
    const list = this.student()?.attendanceList ?? [];
    const subjectId = this.selectedSubjectId();

    const records = subjectId === null ? [...list] : list.filter((item) => item.subjectId === subjectId);
    return records.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
  });

  readonly isTodayMissing = computed(() => {
    const subjectId = this.selectedSubjectId();
    if (subjectId === null) {
      return this.subjects().length > 0 && this.subjectsCheckedToday().size === 0;
    }
    return !this.subjectsCheckedToday().has(subjectId);
  });

  readonly visibleAttendance = computed<AttendanceRecord[]>(() => {
    const list = this.subjectAttendance();
    const date = this.selectedDate();
    return date ? list.filter((item) => this.isSameDay(item.date, date)) : list;
  });

  readonly totalAbsences = computed(() => {
    return this.subjectAttendance().filter((item) => item.isAbsence).length;
  });

  readonly isTodayConfirmed = computed(() => {
    const subjectId = this.selectedSubjectId();
    return subjectId !== null && this.subjectsCheckedToday().has(subjectId);
  });

  readonly dateClass: MatCalendarCellClassFunction<Date> = (cellDate, view) => {
    if (view !== 'month') return '';

    const records = this.subjectAttendance().filter((item) =>
      this.isSameDay(item.date, cellDate)
    );

    const isToday = this.isSameDay(cellDate, new Date());

    if (records.length === 0) {
      return isToday && this.isTodayMissing() ? 'day-today-pending' : 'day-non-class';
    }

    const hasMissing = records.some((item) => !item.present && item.status !== 'pending');
    if (hasMissing) return isToday ? 'day-today-pending' : 'day-absent';

    if (records.some((item) => item.status === 'pending')) return 'day-pending';

    return isToday ? 'day-today-confirmed' : 'day-present';
  };

  ngOnInit(): void {
    this.loadStudentData();
  }

  private isSameDay(a: Date, b: Date): boolean {
    const d1 = new Date(a);
    const d2 = new Date(b);
    return (
      d1.getFullYear() === d2.getFullYear() &&
      d1.getMonth() === d2.getMonth() &&
      d1.getDate() === d2.getDate()
    );
  }

  private toIsoDate(date: Date): string {
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  }

  private parseLocalDate(value: string): Date {
    const [year, month, day] = value.split('-').map(Number);
    return new Date(year, month - 1, day);
  }

  private mapSummaryToRecords(summary: AttendanceSummary): AttendanceRecord[] {
    const today = new Date();

    const absenceDays = new Set(
      summary.subjects.flatMap((subject) =>
        subject.absences.map((day) => `${subject.subject_id}-${day}`)
      )
    );

    const presences: AttendanceRecord[] = summary.presences.map((item) => {
      const itemDate = new Date(item.presence);
      const key = `${item.subject_id}-${this.toIsoDate(itemDate)}`;
      return {
        id: `presence-${item.id}`,
        date: itemDate,
        className: `${item.subject_name} (${item.room})`,
        present: item.status === 'approved',
        isToday: this.isSameDay(itemDate, today),
        subjectId: item.subject_id,
        status: item.status,
        absenceReason: item.status === 'rejected' ? 'Recusada' : undefined,
        isAbsence: item.status === 'rejected' && absenceDays.has(key),
      };
    });

    const rejectedDays = new Set(
      summary.presences
        .filter((item) => item.status === 'rejected')
        .map((item) => `${item.subject_id}-${this.toIsoDate(new Date(item.presence))}`)
    );

    const absences: AttendanceRecord[] = summary.subjects.flatMap((subject) =>
      subject.absences
        .filter((day) => !rejectedDays.has(`${subject.subject_id}-${day}`))
        .map((day) => ({
          id: `absence-${subject.subject_id}-${day}`,
          date: this.parseLocalDate(day),
          className: subject.subject_name,
          present: false,
          subjectId: subject.subject_id,
          isAbsence: true,
        }))
    );

    return [...presences, ...absences].sort(
      (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime()
    );
  }

  private loadStudentData(): void {
    const state = history.state as { student?: Partial<StudentProfile> };
    const stateStudent = state?.student;

    const storedUserRaw = localStorage.getItem('current_user');
    const storedUser: Partial<StudentProfile> | null = storedUserRaw ? JSON.parse(storedUserRaw) : null;

    const registration = String(
      stateStudent?.registration ||
      storedUser?.registration ||
      localStorage.getItem('student_registration') ||
      ''
    );
    const fullName = stateStudent?.full_name ?? storedUser?.full_name ?? 'Aluno';

    const userId = String(stateStudent?.id ?? localStorage.getItem('student_id') ?? '');

    if (!userId) {
      this.logout();
      return;
    }

    this.loadError.set(null);
    this.loadSubjects(userId);

    // GET /api/v1/users/{id}/presences
    this.apiService.get<AttendanceSummary>(`users/${userId}/presences`).subscribe({
      next: (summary) => {
        const attendanceList = this.mapSummaryToRecords(summary);
        const today = new Date();
        this.subjectsCheckedToday.set(
          new Map(
            summary.presences
              .filter((p) => this.isSameDay(new Date(p.presence), today))
              .map((p) => [p.subject_id, p.status] as [number, PresenceStatus])
          )
        );

        this.student.set({
          id: userId,
          name: fullName,
          registration,
          avatarUrl: stateStudent?.avatar?.startsWith('http') ? stateStudent.avatar : undefined,
          attendanceList,
        });

        this.calendar?.updateTodaysDate();
      },
      error: (error: unknown) => {
        if (error instanceof HttpErrorResponse && error.status === 404) {
          this.logout();
          return;
        }
        this.student.set({ id: userId, name: fullName, registration, attendanceList: [] });
        this.loadError.set('Não foi possível carregar suas presenças. Verifique a conexão com a API.');
        this.calendar?.updateTodaysDate();
      },
    });
  }

  onDateSelected(date: Date | null): void {
    const current = this.selectedDate();
    this.selectedDate.set(!date || (current && this.isSameDay(current, date)) ? null : date);
  }

  clearDateFilter(): void {
    this.selectedDate.set(null);
  }

  onRoomInput(event: Event): void {
    this.roomInput.set((event.target as HTMLInputElement).value);
    if (this.roomError() && this.roomInput().trim()) {
      this.roomError.set(false);
    }
  }

  onSubjectChange(event: Event): void {
    const value = Number((event.target as HTMLSelectElement).value);
    this.selectedSubjectId.set(Number.isNaN(value) || value === 0 ? null : value);
    this.checkInError.set(null);
    this.calendar?.updateTodaysDate();
  }

  private loadSubjects(userId: string): void {
    this.apiService.get<SubjectSummary[]>(`subjects?user_id=${userId}`).subscribe({
      next: (subjects) => {
        this.subjects.set(subjects);
        const current = subjects.find((s) => s.id === this.selectedSubjectId());
        this.selectedSubjectId.set(current ? current.id : null);
        this.calendar?.updateTodaysDate();
      },
      error: () => this.subjects.set([]),
    });
  }

  onCheckPresence(): void {
    const currentStudent = this.student();
    if (!currentStudent || this.isTodayConfirmed() || this.isCheckingIn()) return;

    const subjectId = this.selectedSubjectId();
    if (subjectId === null) {
      this.checkInError.set('Você ainda não está vinculado a nenhuma disciplina.');
      return;
    }

    const room = this.roomInput().trim();
    if (!room) {
      this.roomError.set(true);
      return;
    }

    this.roomError.set(false);
    this.checkInError.set(null);
    this.isCheckingIn.set(true);

    // POST /api/v1/users/{id}/presences com body { "subject_id": number, "room": "string" }
    this.apiService
      .post(`users/${currentStudent.id}/presences`, { subject_id: subjectId, room })
      .subscribe({
        next: () => {
          this.isCheckingIn.set(false);
          this.loadStudentData();
        },
        error: (error: unknown) => {
          this.isCheckingIn.set(false);
          this.checkInError.set(
            error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
              ? error.error.detail
              : 'Não foi possível registrar a presença. Verifique a conexão com a API.'
          );
        },
      });
  }

  formatDayLabel(date: Date): string {
    return new Date(date).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
  }

  logout(): void {
    localStorage.removeItem('student_id');
    localStorage.removeItem('student_registration');
    localStorage.removeItem('current_user');
    sessionStorage.removeItem('partial_student');
    void this.router.navigate(['/']);
  }
}
