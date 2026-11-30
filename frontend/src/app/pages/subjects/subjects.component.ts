import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';
import { StudentProfile } from '../../models/student.model';
import { SubjectDetail, SubjectSummary, UserListItem } from '../../models/subject.model';

interface FeedbackMessage {
  text: string;
  type: 'error' | 'success';
}

@Component({
  selector: 'app-subjects',
  standalone: true,
  templateUrl: './subjects.component.html',
  styleUrl: './subjects.component.scss',
})
export class SubjectsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  readonly professor = signal<Partial<StudentProfile> | null>(null);
  readonly subjects = signal<SubjectSummary[]>([]);
  readonly users = signal<UserListItem[]>([]);
  readonly selected = signal<SubjectDetail | null>(null);
  readonly newName = signal('');
  readonly renameValue = signal('');
  readonly professorToAdd = signal('');
  readonly studentToAdd = signal('');
  readonly message = signal<FeedbackMessage | null>(null);
  readonly isBusy = signal(false);

  readonly availableProfessors = computed(() => {
    const linked = new Set(this.selected()?.professors.map((p) => p.id) ?? []);
    return this.users().filter((u) => u.professor && !linked.has(u.id));
  });

  readonly availableStudents = computed(() => {
    const linked = new Set(this.selected()?.students.map((s) => s.id) ?? []);
    return this.users().filter((u) => !u.professor && !linked.has(u.id));
  });

  ngOnInit(): void {
    const raw = localStorage.getItem('current_user');
    this.professor.set(raw ? (JSON.parse(raw) as Partial<StudentProfile>) : null);
    void this.run(async () => {
      await Promise.all([this.loadSubjects(), this.loadUsers()]);
    });
  }

  valueOf(event: Event): string {
    return (event.target as HTMLInputElement | HTMLSelectElement).value;
  }

  professorNames(subject: SubjectSummary): string {
    return subject.professors.map((p) => p.full_name).join(', ');
  }

  async createSubject(): Promise<void> {
    const name = this.newName().trim();
    const professorId = this.professorId();
    if (name.length < 2) {
      this.message.set({ text: 'Informe o nome da disciplina (mínimo de 2 letras).', type: 'error' });
      return;
    }
    if (professorId === null) return;

    await this.run(async () => {
      const created = await firstValueFrom(
        this.api.post<SubjectDetail, { name: string; professor_id: number }>('subjects', {
          name,
          professor_id: professorId,
        })
      );
      this.newName.set('');
      await this.loadSubjects();
      this.openDetail(created);
      this.message.set({ text: `Disciplina "${created.name}" criada.`, type: 'success' });
    });
  }

  async selectSubject(subjectId: number): Promise<void> {
    if (this.selected()?.id === subjectId) {
      this.selected.set(null);
      return;
    }
    await this.run(async () => {
      this.openDetail(await firstValueFrom(this.api.get<SubjectDetail>(`subjects/${subjectId}`)));
    });
  }

  async renameSubject(): Promise<void> {
    const subject = this.selected();
    const name = this.renameValue().trim();
    if (!subject) return;
    if (name.length < 2) {
      this.message.set({ text: 'Informe o nome da disciplina (mínimo de 2 letras).', type: 'error' });
      return;
    }

    await this.run(async () => {
      const updated = await firstValueFrom(
        this.api.update<SubjectDetail, { name: string }>(`subjects/${subject.id}`, { name })
      );
      this.openDetail(updated);
      await this.loadSubjects();
      this.message.set({ text: 'Nome da disciplina atualizado.', type: 'success' });
    });
  }

  async deleteSubject(): Promise<void> {
    const subject = this.selected();
    if (!subject) return;
    const confirmed = confirm(
      `Excluir a disciplina "${subject.name}"? Os vínculos e as presenças dela também serão apagados.`
    );
    if (!confirmed) return;

    await this.run(async () => {
      await firstValueFrom(this.api.delete(`subjects/${subject.id}`));
      this.selected.set(null);
      await this.loadSubjects();
      this.message.set({ text: `Disciplina "${subject.name}" excluída.`, type: 'success' });
    });
  }

  async addProfessor(): Promise<void> {
    await this.addMember('professors', this.professorToAdd());
  }

  async addStudent(): Promise<void> {
    await this.addMember('students', this.studentToAdd());
  }

  async removeProfessor(userId: number): Promise<void> {
    const subject = this.selected();
    if (!subject) return;

    await this.run(async () => {
      const updated = await firstValueFrom(
        this.api.delete<SubjectDetail>(`subjects/${subject.id}/professors/${userId}`)
      );
      if (userId === this.professorId()) {
        this.selected.set(null);
      } else {
        this.openDetail(updated);
      }
      await this.loadSubjects();
    });
  }

  async removeStudent(userId: number): Promise<void> {
    const subject = this.selected();
    if (!subject) return;

    await this.run(async () => {
      const updated = await firstValueFrom(
        this.api.delete<SubjectDetail>(`subjects/${subject.id}/students/${userId}`)
      );
      this.openDetail(updated);
      await this.loadSubjects();
    });
  }

  back(): void {
    void this.router.navigate(['/dashboard-professor']);
  }

  private async addMember(kind: 'professors' | 'students', userId: string): Promise<void> {
    const subject = this.selected();
    if (!subject || !userId) return;

    await this.run(async () => {
      const updated = await firstValueFrom(
        this.api.post<SubjectDetail, { user_id: number }>(`subjects/${subject.id}/${kind}`, {
          user_id: Number(userId),
        })
      );
      this.openDetail(updated);
      await this.loadSubjects();
    });
  }

  private openDetail(detail: SubjectDetail): void {
    this.selected.set(detail);
    this.renameValue.set(detail.name);
    this.professorToAdd.set('');
    this.studentToAdd.set('');
  }

  private async loadSubjects(): Promise<void> {
    const professorId = this.professorId();
    if (professorId === null) return;
    this.subjects.set(
      await firstValueFrom(this.api.get<SubjectSummary[]>(`subjects?user_id=${professorId}`))
    );
  }

  private async loadUsers(): Promise<void> {
    this.users.set(await firstValueFrom(this.api.get<UserListItem[]>('users')));
  }

  private professorId(): number | null {
    const id = this.professor()?.id;
    return id === undefined || id === null ? null : Number(id);
  }

  private async run(action: () => Promise<void>): Promise<void> {
    if (this.isBusy()) return;
    this.isBusy.set(true);
    this.message.set(null);
    try {
      await action();
    } catch (error) {
      this.message.set({ text: this.errorText(error), type: 'error' });
    } finally {
      this.isBusy.set(false);
    }
  }

  private errorText(error: unknown): string {
    if (error instanceof HttpErrorResponse && typeof error.error?.detail === 'string') {
      return error.error.detail;
    }
    return 'Não foi possível concluir a operação. Verifique a conexão com a API.';
  }
}
