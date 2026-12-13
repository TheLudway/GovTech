import { Pipe, PipeTransform } from '@angular/core';

/**
 * Pesos colombianos en formato legible: desde un millón se muestran en millones
 * ("$ 118.000 M" = 118.000 millones). Por debajo, el valor completo.
 */
@Pipe({ name: 'copCorto' })
export class CopCortoPipe implements PipeTransform {
  transform(valor: number | null | undefined): string {
    return copCorto(valor ?? 0);
  }
}

export function copCorto(n: number): string {
  if (Math.abs(n) >= 1_000_000) {
    return `$ ${(n / 1_000_000).toLocaleString('es-CO', { maximumFractionDigits: 1 })} M`;
  }
  return `$ ${n.toLocaleString('es-CO', { maximumFractionDigits: 0 })}`;
}

/** Valor completo, para el texto que aparece al pasar el mouse. */
export function copCompleto(n: number): string {
  return `$ ${n.toLocaleString('es-CO', { maximumFractionDigits: 0 })}`;
}
