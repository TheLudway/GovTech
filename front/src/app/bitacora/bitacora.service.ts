import { Injectable, signal } from '@angular/core';
import { EntradaBitacora, NuevaEntrada, ResultadoVerificacion, anexar, verificarCadena } from './bitacora';

export const STORAGE_BITACORA = 'govtech_bitacora_v1';

/**
 * Bitácora del prototipo, guardada en localStorage del navegador.
 * Solo permite anexar. En producción debe vivir en el backend.
 */
@Injectable({ providedIn: 'root' })
export class BitacoraService {
  private readonly _entradas = signal<EntradaBitacora[]>(leer());
  readonly entradas = this._entradas.asReadonly();

  /** Serializa las escrituras para que dos cambios seguidos no rompan la cadena. */
  private cola: Promise<unknown> = Promise.resolve();

  anexar(nueva: NuevaEntrada): Promise<EntradaBitacora> {
    const tarea = this.cola.then(async () => {
      const entrada = await anexar(this._entradas(), nueva);
      const cadena = [...this._entradas(), entrada];
      this._entradas.set(cadena);
      guardar(cadena);
      return entrada;
    });
    this.cola = tarea.catch(() => undefined);
    return tarea;
  }

  verificar(): Promise<ResultadoVerificacion> {
    return verificarCadena(leer());
  }

  /** Solo para reiniciar los datos de demostración. */
  borrarTodo(): void {
    this._entradas.set([]);
    localStorage.removeItem(STORAGE_BITACORA);
  }
}

function leer(): EntradaBitacora[] {
  try {
    const raw = localStorage.getItem(STORAGE_BITACORA);
    return raw ? (JSON.parse(raw) as EntradaBitacora[]) : [];
  } catch {
    return [];
  }
}

function guardar(cadena: EntradaBitacora[]): void {
  try {
    localStorage.setItem(STORAGE_BITACORA, JSON.stringify(cadena));
  } catch {
    // Sin localStorage la bitácora solo vive en memoria.
  }
}
