import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { CromaKeyCard } from '../../croma/croma-key-card';
import { Empresa, Macrosector, PaginaCroma } from '../../croma/empresa.model';
import { EmpresasService } from '../../croma/empresas.service';

@Component({
  selector: 'app-empresas',
  imports: [ReactiveFormsModule, DecimalPipe, DatePipe, CromaKeyCard],
  templateUrl: './empresas.html',
})
export class EmpresasPage {
  private readonly empresas = inject(EmpresasService);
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

  protected buscar(): void {
    this.cargar(1);
  }

  protected limpiar(): void {
    this.consulta?.unsubscribe();
    this.cargando.set(false);
    this.pagina.set(null);
    this.error.set(null);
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
