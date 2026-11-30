import { Observable, catchError, of } from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import {
  MatDatepickerModule,
  MatCalendarCellClassFunction,
} from '@angular/material/datepicker';
import { provideNativeDateAdapter } from '@angular/material/core';
import { ApiService } from '../services/api.service';
import { StudentProfile } from '../models/student.model';
import { PresenceStatus, SubjectAttendance, SubjectSummary } from '../models/subject.model';
import { Component, computed, inject, OnInit, signal } from '@angular/core';

const SELECTED_SUBJECT_KEY = 'professor_subject_id';

export interface ClassStudentRow {
  id: number;
  registration: string;
  full_name: string;
  avatar: string;
  presentToday: boolean;
  lastCheckIn?: Date;
  presenceId: number | null;
  room: string | null;
  status: PresenceStatus | null;
}

@Component({
  selector: 'app-dashboard-professor',
  standalone: true,
  imports: [MatDatepickerModule],
  providers: [provideNativeDateAdapter()],
  templateUrl: './dashboard-professor.component.html',
  styleUrl: './dashboard-professor.component.scss',
})
export class DashboardProfessorComponent implements OnInit {
  private readonly apiService = inject(ApiService);
  private readonly router = inject(Router);

  readonly professor = signal<Partial<StudentProfile> | null>(null);
  readonly subjects = signal<SubjectSummary[]>([]);
  readonly selectedSubjectId = signal<number | null>(null);
  readonly classStudents = signal<ClassStudentRow[]>([]);
  readonly selectedDate = signal<Date>(new Date());
  readonly isLoadingClass = signal(false);
  readonly isSaving = signal(false);
  readonly room = signal('');
  readonly roomError = signal(false);
  readonly feedback = signal<string | null>(null);

  readonly presentCount = computed(
    () => this.classStudents().filter((s) => s.presentToday).length
  );

  readonly totalStudents = computed(() => this.classStudents().length);

  readonly pendingCount = computed(
    () => this.classStudents().filter((s) => s.status === 'pending').length
  );

  readonly isTodaySelected = computed(() => this.isSameDay(this.selectedDate(), new Date()));

  readonly dateClass: MatCalendarCellClassFunction<Date> = (cellDate, view) => {
    if (view !== 'month') return '';
    const isToday = this.isSameDay(cellDate, new Date());
    return isToday ? 'day-today-professor' : '';
  };

  ngOnInit(): void {
    this.loadProfessorAndSubjects();
  }

  onDateSelected(date: Date | null): void {
    if (!date) return;
    this.selectedDate.set(date);
    this.feedback.set(null);
    this.loadAttendance();
  }

  onSubjectChange(event: Event): void {
    const value = Number((event.target as HTMLSelectElement).value);
    this.selectedSubjectId.set(Number.isNaN(value) ? null : value);
    localStorage.setItem(SELECTED_SUBJECT_KEY, String(value));
    this.feedback.set(null);
    this.loadAttendance();
  }

  onRoomInput(event: Event): void {
    this.room.set((event.target as HTMLInputElement).value);
    if (this.roomError() && this.room().trim()) {
      this.roomError.set(false);
    }
  }

  goToSubjects(): void {
    void this.router.navigate(['/disciplinas']);
  }

  private loadProfessorAndSubjects(): void {
    const state = history.state as { student?: Partial<StudentProfile> };
    const storedUserRaw = localStorage.getItem('current_user');
    const cachedProf: Partial<StudentProfile> | null = storedUserRaw
      ? JSON.parse(storedUserRaw)
      : null;

    const initialProf = state?.student ?? cachedProf;
    const storedId = localStorage.getItem('student_id') ?? '';

    if (initialProf) {
      this.professor.set(initialProf);
      localStorage.setItem('current_user', JSON.stringify(initialProf));
    }

    const professor$: Observable<Partial<StudentProfile> | null> = initialProf
      ? of(initialProf)
      : storedId
        ? this.apiService.get<StudentProfile>(`users/${storedId}`).pipe(
            catchError(() => of(null))
          )
        : of(null);

    professor$.subscribe((prof) => {
      if (prof) {
        this.professor.set(prof);
        localStorage.setItem('current_user', JSON.stringify(prof));
      }
      this.loadSubjects();
    });
  }

  private loadSubjects(): void {
    const professorId = this.professor()?.id;
    if (professorId === undefined || professorId === null) return;

    this.apiService.get<SubjectSummary[]>(`subjects?user_id=${professorId}`).subscribe({
      next: (subjects) => {
        this.subjects.set(subjects);
        const remembered = Number(localStorage.getItem(SELECTED_SUBJECT_KEY));
        const current = subjects.find((s) => s.id === remembered) ?? subjects[0];
        this.selectedSubjectId.set(current ? current.id : null);
        this.loadAttendance();
      },
      error: () => this.feedback.set('Não foi possível carregar suas disciplinas.'),
    });
  }

  private loadAttendance(): void {
    const subjectId = this.selectedSubjectId();
    if (subjectId === null) {
      this.classStudents.set([]);
      return;
    }

    this.isLoadingClass.set(true);
    this.apiService
      .get<SubjectAttendance>(`subjects/${subjectId}/attendance?date=${this.toIsoDate(this.selectedDate())}`)
      .subscribe({
        next: (attendance) => {
          this.classStudents.set(
            attendance.students.map((entry) => ({
              id: entry.user_id,
              registration: entry.registration,
              full_name: entry.full_name,
              avatar: entry.avatar || '🎓',
              presentToday: entry.present,
              lastCheckIn: entry.presence ? new Date(entry.presence) : undefined,
              presenceId: entry.presence_id,
              room: entry.room,
              status: entry.status,
            }))
          );
          this.isLoadingClass.set(false);
        },
        error: () => {
          this.classStudents.set([]);
          this.isLoadingClass.set(false);
          this.feedback.set('Não foi possível carregar a chamada desta disciplina.');
        },
      });
  }

  toggleStudentPresence(student: ClassStudentRow): void {
    const subjectId = this.selectedSubjectId();
    const professorId = this.professor()?.id;
    if (subjectId === null || professorId === undefined || this.isSaving()) return;

    if (student.status === 'pending' || student.status === 'rejected') return;

    if (!this.isTodaySelected()) {
      this.feedback.set('A chamada só pode ser alterada no dia de hoje.');
      return;
    }

    if (student.presentToday) {
      if (student.presenceId === null) return;
      this.save(this.apiService.delete(`users/${student.id}/presences/${student.presenceId}`));
      return;
    }

    const room = this.room().trim();
    if (!room) {
      this.roomError.set(true);
      this.feedback.set('Informe a sala antes de marcar a presença.');
      return;
    }

    this.save(
      this.apiService.post(`subjects/${subjectId}/attendance`, {
        professor_id: Number(professorId),
        student_id: student.id,
        room,
      })
    );
  }

  reviewPresence(student: ClassStudentRow, status: 'approved' | 'rejected', event: Event): void {
    event.stopPropagation();
    const subjectId = this.selectedSubjectId();
    const professorId = this.professor()?.id;
    if (
      subjectId === null ||
      professorId === undefined ||
      student.presenceId === null ||
      this.isSaving()
    ) {
      return;
    }

    this.save(
      this.apiService.update(`subjects/${subjectId}/attendance/${student.presenceId}/review`, {
        professor_id: Number(professorId),
        status,
      })
    );
  }

  formatTime(date?: Date): string {
    if (!date) return '';
    return new Date(date).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  }

  logout(): void {
    localStorage.removeItem('student_id');
    localStorage.removeItem('student_registration');
    localStorage.removeItem('current_user');
    localStorage.removeItem(SELECTED_SUBJECT_KEY);
    sessionStorage.removeItem('partial_student');
    this.router.navigate(['/']);
  }

  private save(request: Observable<unknown>): void {
    this.isSaving.set(true);
    this.feedback.set(null);
    request.subscribe({
      next: () => {
        this.isSaving.set(false);
        this.loadAttendance();
      },
      error: (error: unknown) => {
        this.isSaving.set(false);
        this.feedback.set(
          error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
            ? error.error.detail
            : 'Não foi possível salvar a chamada. Verifique a conexão com a API.'
        );
        this.loadAttendance();
      },
    });
  }

  private toIsoDate(date: Date): string {
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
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
}
