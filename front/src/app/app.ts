import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { CromaKeyService, pareceLlaveCroma } from './croma/croma-key.service';
import { Empresa, Macrosector, PaginaCroma } from './croma/empresa.model';
import { EmpresasService } from './croma/empresas.service';

@Component({
  selector: 'app-root',
  imports: [ReactiveFormsModule, DecimalPipe, DatePipe],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private readonly empresas = inject(EmpresasService);
  protected readonly llave = inject(CromaKeyService);
  private consulta?: Subscription;

  protected readonly macrosectores: Macrosector[] = [
    'any',
    'agropecuario',
    'minero',
    'manufactura',
    'construccion',
    'comercio',
    'servicios',
    'transporte',
  ];
  protected readonly tamanos = [10, 20, 50, 100];

  protected readonly llaveForm = inject(FormBuilder).nonNullable.group({ key: '' });
  protected readonly mostrarLlave = signal(false);
  protected readonly llaveEnmascarada = computed(() => {
    const k = this.llave.key();
    return k ? `${k.slice(0, 11)}…${k.slice(-4)}` : null;
  });

  protected readonly filtros = inject(FormBuilder).nonNullable.group({
    query: '',
    department: '',
    macrosector: 'any' as Macrosector,
    per_page: 20,
  });

  protected readonly pagina = signal<PaginaCroma<Empresa> | null>(null);
  protected readonly cargando = signal(false);
  protected readonly error = signal<string | null>(null);

  protected readonly hayAnterior = computed(() => (this.pagina()?.page ?? 1) > 1);
  protected readonly haySiguiente = computed(() => {
    const p = this.pagina();
    if (!p) return false;
    // Si el total no es exacto, puede haber más páginas aunque se pase de total_pages.
    return p.page < p.total_pages || (!p.total_is_exact && p.count === p.per_page);
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.consulta?.unsubscribe());
    this.cargar(1);
  }

  /** Aviso si lo escrito no tiene forma de llave de Croma. */
  protected formatoDudoso(): boolean {
    const v = this.llaveForm.controls.key.value;
    return v.trim() !== '' && !pareceLlaveCroma(v);
  }

  protected guardarLlave(): void {
    this.llave.guardar(this.llaveForm.controls.key.value);
    this.llaveForm.reset();
    this.mostrarLlave.set(false);
    this.cargar(1);
  }

  protected olvidarLlave(): void {
    this.llave.olvidar();
    this.pagina.set(null);
    this.error.set(null);
  }

  protected buscar(): void {
    this.cargar(1);
  }

  protected irA(page: number): void {
    this.cargar(page);
  }

  private cargar(page: number): void {
    this.consulta?.unsubscribe();
    this.cargando.set(true);
    this.error.set(null);

    const f = this.filtros.getRawValue();
    this.consulta = this.empresas
      .buscar({
        query: f.query.trim(),
        department: f.department.trim(),
        macrosector: f.macrosector,
        per_page: Number(f.per_page),
        page,
      })
      .subscribe({
        next: (p) => {
          this.pagina.set(p);
          this.cargando.set(false);
        },
        error: (e: Error) => {
          this.error.set(e.message);
          this.cargando.set(false);
        },
      });
  }
}
