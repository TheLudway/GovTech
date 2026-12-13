// Utilidades comunes de persistencia y validación del prototipo.

/** Error con la lista de reglas incumplidas, para mostrarlas al usuario. */
export class ErrorDeValidacion extends Error {
  constructor(readonly errores: string[]) {
    super(errores.join(' '));
  }
}

export function leerJson<T>(clave: string, porDefecto: T): T {
  try {
    const raw = localStorage.getItem(clave);
    return raw ? (JSON.parse(raw) as T) : porDefecto;
  } catch {
    return porDefecto;
  }
}

export function guardarJson(clave: string, valor: unknown): void {
  try {
    localStorage.setItem(clave, JSON.stringify(valor));
  } catch {
    // Sin localStorage los datos solo viven en memoria.
  }
}

/** Fecha local de hoy en formato yyyy-mm-dd. */
export function hoyISO(): string {
  return new Date().toLocaleDateString('en-CA');
}
