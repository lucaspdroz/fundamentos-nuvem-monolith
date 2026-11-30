import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';
import { StudentProfile } from '../../models/student.model';

interface StudentUpsertPayload {
  registration: string;
  full_name: string;
  avatar: string;
  course: string;
  turn: string;
  professor: boolean;
  presence?: string;
}

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [ReactiveFormsModule],
  templateUrl: './register.component.html',
  styleUrl: './register.component.scss',
})
export class RegisterComponent implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly apiService = inject(ApiService);
  private readonly router = inject(Router);

  readonly isSubmitting = signal(false);
  readonly errorMessage = signal<string | null>(null);

  private registration = '';
  private existingNumericId?: string | number;
  private isProfessor = false;

  readonly now = new Date();

  readonly registerForm = this.fb.nonNullable.group({
    registration: ['', [Validators.required, Validators.minLength(4)]],
    full_name: ['', [Validators.required, Validators.minLength(3)]],
    avatar: ['🧉', [Validators.required]],
    presence: [this.toDateTimeLocalString(this.now), [Validators.required]],
    course: ['', [Validators.required]],
    turn: ['Noite', [Validators.required]],
    professor: [false],
  });

  ngOnInit(): void {
    const state = history.state as { registration?: string };
    const prefilled = String(
      state?.registration || sessionStorage.getItem('pending_registration') || ''
    ).trim();

    if (prefilled) {
      this.registerForm.controls.registration.setValue(prefilled);
    }
  }

  isInvalid(field: 'registration' | 'full_name' | 'avatar' | 'course' | 'turn'): boolean {
    const control = this.registerForm.controls[field];
    return control.invalid && (control.touched || control.dirty);
  }

async onSubmit(): Promise<void> {
    if (this.isSubmitting()) {
      return;
    }

    if (this.registerForm.invalid) {
      this.registerForm.markAllAsTouched();
      this.errorMessage.set('Preencha os campos destacados.');
      return;
    }

    this.isSubmitting.set(true);
    this.errorMessage.set(null);

    const raw = this.registerForm.getRawValue();
    this.registration = raw.registration.trim();

    const payload: StudentUpsertPayload = {
      registration: this.registration,
      full_name: raw.full_name.trim(),
      avatar: raw.avatar.trim(),
      course: raw.course.trim(),
      turn: raw.turn,
      professor: raw.professor,
      presence: new Date(raw.presence).toISOString(),
    };

    try {
      const savedStudent = await firstValueFrom(
        this.apiService.post<StudentProfile, StudentUpsertPayload>('users', payload)
      );

      await this.finishAndRedirect(savedStudent);
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 409) {
        this.registerForm.controls.registration.setErrors({ duplicated: true });
        this.registerForm.controls.registration.markAsTouched();
        this.errorMessage.set('Esta matrícula já está cadastrada. Use a tela de login para entrar.');
        return;
      }

      if (error instanceof HttpErrorResponse && error.status === 422) {
        this.errorMessage.set('Verifique os dados preenchidos.');
        return;
      }

      this.errorMessage.set('Erro ao salvar os dados do aluno. Verifique a conexão com a API.');
    } finally {
      this.isSubmitting.set(false);
    }
}

  async onBack(): Promise<void> {
    sessionStorage.removeItem('pending_registration');
    await this.router.navigate(['/']);
  }

  private async finishAndRedirect(user: StudentProfile): Promise<void> {
    const normalizedUser: StudentProfile = {
      ...user,
      professor: Boolean(user.professor),
    };

    sessionStorage.removeItem('pending_registration');
    sessionStorage.removeItem('partial_student');

    localStorage.setItem('current_user', JSON.stringify(normalizedUser));
    localStorage.setItem('student_id', String(normalizedUser.id ?? this.registration));
    localStorage.setItem('student_registration', String(normalizedUser.registration ?? this.registration));

    const targetRoute = normalizedUser.professor ? '/dashboard-professor' : '/dashboard';
    await this.router.navigate([targetRoute], {
      state: { student: normalizedUser },
    });
  }

  private toDateTimeLocalString(date: Date): string {
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }
}
