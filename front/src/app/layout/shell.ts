import { Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter, map } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { PERFILES } from '../auth/perfiles';
import { CromaKeyService } from '../croma/croma-key.service';
import { TIPOS_EMERGENCIA } from '../emergencias/emergencias.domain';
import { EmergenciasStore } from '../emergencias/emergencias.store';
import { ITEMS_MENU, menuPara } from './menu';

/** Ancho desde el que la barra lateral queda fija (breakpoint lg de Bootstrap). */
const ESCRITORIO = 992;

@Component({
  selector: 'app-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './shell.html',
  host: {
    '(document:click)': 'clicFuera($event)',
    '(document:keydown.escape)': 'cerrarMenus()',
  },
})
export class Shell {
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  protected readonly croma = inject(CromaKeyService);
  protected readonly emergencias = inject(EmergenciasStore);
  protected readonly TIPOS_EMERGENCIA = TIPOS_EMERGENCIA;

  private readonly menuUsuarioRef = viewChild<ElementRef<HTMLElement>>('menuUsuario');

  /** Escritorio: barra lateral solo con íconos. */
  protected readonly colapsado = signal(false);
  /** Móvil: barra lateral desplegada sobre el contenido. */
  protected readonly abierto = signal(false);
  protected readonly menuUsuarioAbierto = signal(false);

  protected readonly menu = computed(() => {
    const u = this.auth.usuario();
    return u ? menuPara(u.perfil) : [];
  });
  protected readonly perfil = computed(() => {
    const u = this.auth.usuario();
    return u ? PERFILES[u.perfil] : null;
  });

  private readonly url = toSignal(
    this.router.events.pipe(
      filter((e) => e instanceof NavigationEnd),
      map((e) => e.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );
  protected readonly paginaActual = computed(() => {
    const ruta = this.url().split(/[?#]/)[0].split('/').filter(Boolean)[0] ?? 'panel';
    return ITEMS_MENU.find((i) => i.ruta === ruta) ?? null;
  });

  constructor() {
    // Al navegar en móvil se cierra la barra lateral.
    this.router.events
      .pipe(
        filter((e) => e instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.abierto.set(false));
  }

  protected alternarMenuLateral(): void {
    if (window.innerWidth >= ESCRITORIO) {
      this.colapsado.update((v) => !v);
    } else {
      this.abierto.update((v) => !v);
    }
  }

  protected alternarMenuUsuario(): void {
    this.menuUsuarioAbierto.update((v) => !v);
  }

  protected cerrarMenus(): void {
    this.menuUsuarioAbierto.set(false);
    this.abierto.set(false);
  }

  protected clicFuera(evento: MouseEvent): void {
    const ref = this.menuUsuarioRef()?.nativeElement;
    if (ref && !ref.contains(evento.target as Node)) {
      this.menuUsuarioAbierto.set(false);
    }
  }

  protected cerrarSesion(): void {
    this.menuUsuarioAbierto.set(false);
    this.auth.cerrarSesion();
    void this.router.navigateByUrl('/login');
  }
}
