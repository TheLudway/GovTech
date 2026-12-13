import { Injectable, computed, inject, signal } from '@angular/core';
import { CromaKeyService } from '../croma/croma-key.service';
import { PERFILES, Perfil } from './perfiles';

export interface Usuario {
  nombre: string;
  correo: string;
  organizacion: string;
  perfil: Perfil;
}

const STORAGE_KEY = 'govtech_sesion';

/**
 * Sesión de demostración: no hay autenticación real todavía.
 * En producción los permisos los asigna la organización (ADR 0005), no un selector.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly croma = inject(CromaKeyService);
  private readonly _usuario = signal<Usuario | null>(leer());

  readonly usuario = this._usuario.asReadonly();
  readonly iniciales = computed(() => {
    const nombre = this._usuario()?.nombre.trim() ?? '';
    const partes = nombre.split(/\s+/).filter(Boolean);
    return ((partes[0]?.[0] ?? '') + (partes[1]?.[0] ?? '')).toUpperCase() || '?';
  });

  /** Usuario y perfil tal como se registran en la bitácora. */
  firma(): { usuario: string; perfil: string } {
    const u = this._usuario();
    return u
      ? { usuario: `${u.nombre} <${u.correo}>`, perfil: PERFILES[u.perfil].nombre }
      : { usuario: 'Sistema', perfil: 'sistema' };
  }

  esCoordinador(): boolean {
    return this._usuario()?.perfil === 'coordinador';
  }

  iniciarSesion(usuario: Usuario): void {
    this._usuario.set(usuario);
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(usuario));
    } catch {
      // Sin sessionStorage la sesión solo vive en memoria.
    }
  }

  /** Cierra la sesión y olvida la llave de Croma ingresada en la interfaz. */
  cerrarSesion(): void {
    this._usuario.set(null);
    this.croma.olvidar();
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Nada que borrar.
    }
  }
}

function leer(): Usuario | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Usuario) : null;
  } catch {
    return null;
  }
}
