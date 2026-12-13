import { Injectable, signal } from '@angular/core';

const STORAGE_KEY = 'croma_api_key';

/**
 * Guarda la llave de Croma que el usuario ingresa en la interfaz.
 * Usa sessionStorage: se borra al cerrar la pestaña y no se comparte entre pestañas.
 */
@Injectable({ providedIn: 'root' })
export class CromaKeyService {
  private readonly _key = signal<string | null>(leer());
  readonly key = this._key.asReadonly();

  guardar(key: string): void {
    const limpia = normalizarLlave(key);
    if (!limpia) {
      this.olvidar();
      return;
    }
    this._key.set(limpia);
    try {
      sessionStorage.setItem(STORAGE_KEY, limpia);
    } catch {
      // Sin sessionStorage la llave solo vive en memoria.
    }
  }

  olvidar(): void {
    this._key.set(null);
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Nada que borrar.
    }
  }
}

/**
 * Limpia lo que se suele pegar junto con la llave: "Bearer ", "CROMA_API_KEY=",
 * comillas, espacios y saltos de línea. Una llave de Croma no tiene espacios.
 */
export function normalizarLlave(valor: string): string {
  return valor
    .trim()
    .replace(/^CROMA_API_KEY\s*=\s*/i, '')
    .replace(/^Authorization\s*:\s*/i, '')
    .replace(/^Bearer\s+/i, '')
    .replace(/^["'`]+|["'`]+$/g, '')
    .replace(/\s+/g, '');
}

/** true si parece una llave de Croma (croma_live_... o croma_test_...). */
export function pareceLlaveCroma(valor: string): boolean {
  return /^croma_[a-z]+_\S+$/.test(normalizarLlave(valor));
}

function leer(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
