import { Component, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../auth/auth.service';
import { PERFILES, Perfil, TODOS_LOS_PERFILES } from '../../auth/perfiles';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  templateUrl: './login.html',
})
export class LoginPage {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly perfiles = TODOS_LOS_PERFILES.map((id) => ({ id, ...PERFILES[id] }));

  protected readonly form = inject(FormBuilder).nonNullable.group({
    nombre: ['', [Validators.required, Validators.maxLength(80)]],
    correo: ['', [Validators.required, Validators.email]],
    organizacion: ['', [Validators.maxLength(120)]],
    perfil: ['coordinador' as Perfil, Validators.required],
  });

  protected ingresar(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const v = this.form.getRawValue();
    this.auth.iniciarSesion({
      nombre: v.nombre.trim(),
      correo: v.correo.trim(),
      organizacion: v.organizacion.trim() || 'Sin organización',
      perfil: v.perfil,
    });
    void this.router.navigateByUrl('/panel');
  }

  protected invalido(campo: 'nombre' | 'correo'): boolean {
    const c = this.form.controls[campo];
    return c.invalid && c.touched;
  }
}
