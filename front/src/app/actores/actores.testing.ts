import { HttpTestingController } from '@angular/common/http/testing';

/**
 * RubrosStore consulta sola la Bolsa Total real al seleccionar una Emergencia (actores-api.service.ts).
 * Las pruebas que no verifican esa consulta deben vaciarla antes de `http.verify()`.
 */
export function flushBolsaTotal(http: HttpTestingController, bolsaTotalCop = 0): void {
  for (const req of http.match((r) => r.url === '/api/actores/bolsa-total')) {
    req.flush({ emergencia_id: req.request.params.get('emergencia_id') ?? '', bolsa_total_cop: bolsaTotalCop });
  }
}

/**
 * Deja correr el `effect()` de RubrosStore (y el `.then()` de su fetch de Bolsa Total) tras un
 * cambio de señal, antes de intentar emparejar o responder la petición HTTP que dispara.
 */
export function esperarEfectos(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}
