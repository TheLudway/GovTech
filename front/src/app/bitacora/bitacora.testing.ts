// Solo para pruebas: servidor de Bitácora en memoria que imita /api/bitacora del backend.
// Lo usan las pruebas de los módulos que escriben en la Bitácora (rubros, emergencias, prefacturas),
// que no prueban la Bitácora en sí. El contrato real se prueba en bitacora.spec.ts y en el backend.
import { HttpInterceptorFn, HttpRequest, HttpResponse } from '@angular/common/http';
import { of } from 'rxjs';
import { EntradaBitacora, IntegridadBitacora, PaginaBitacora } from './bitacora';
import { BITACORA_URL } from './bitacora.service';

const GENESIS = '0'.repeat(64);

interface CuerpoEvento {
  tipo_evento: string;
  responsable: string;
  resumen: string;
  motivo?: string | null;
  emergencia_id?: string | null;
  evidencia_ref?: string;
  datos?: Record<string, unknown> | null;
}

export class BitacoraFalsa {
  readonly entradas: EntradaBitacora[] = [];

  /** Los tipos de evento anexados, en orden. */
  tipos(): string[] {
    return this.entradas.map((e) => e.tipo_evento);
  }

  ultima(): EntradaBitacora | undefined {
    return this.entradas.at(-1);
  }

  anexar(c: CuerpoEvento): EntradaBitacora {
    const seq = this.entradas.length + 1;
    const entrada: EntradaBitacora = {
      seq,
      fecha: new Date().toISOString(),
      tipo_evento: c.tipo_evento,
      responsable: c.responsable,
      validacion_id: '',
      resumen: c.resumen,
      evidencia_ref: c.evidencia_ref ?? '',
      prev_hash: this.entradas.at(-1)?.hash ?? GENESIS,
      hash: seq.toString(16).padStart(64, 'f'),
      origen: 'PLATAFORMA',
      emergencia_id: c.emergencia_id ?? null,
      motivo: c.motivo ?? null,
      datos: c.datos ?? null,
    };
    this.entradas.push(entrada);
    return entrada;
  }

  integridad(): IntegridadBitacora {
    return { integra: true, total_entradas: this.entradas.length, seq_alterada: null, ultimo_hash: this.entradas.at(-1)?.hash ?? GENESIS };
  }

  consultar(req: HttpRequest<unknown>): PaginaBitacora {
    const p = req.params;
    const tipos = p.getAll('tipo_evento') ?? [];
    const emergencia = p.get('emergencia_id');
    const origen = p.get('origen');
    const offset = Number(p.get('offset') ?? 0);
    const limit = Number(p.get('limit') ?? 100);
    const orden = (p.get('orden') ?? 'desc') as 'asc' | 'desc';
    let lista = this.entradas.filter(
      (e) => (!tipos.length || tipos.includes(e.tipo_evento)) && (!emergencia || e.emergencia_id === emergencia) && (!origen || e.origen === origen),
    );
    if (orden === 'desc') lista = [...lista].reverse();
    return { total: lista.length, offset, limit, orden, integridad: this.integridad(), entradas: lista.slice(offset, offset + limit) };
  }
}

/** Interceptor que atiende /api/bitacora en memoria y deja pasar todo lo demás. */
export function bitacoraEnMemoria(servidor: BitacoraFalsa = new BitacoraFalsa()): HttpInterceptorFn {
  return (req, next) => {
    const url = req.url;
    if (url === `${BITACORA_URL}/eventos` && req.method === 'POST') {
      return of(new HttpResponse({ status: 201, body: servidor.anexar(req.body as CuerpoEvento) }));
    }
    if (url === `${BITACORA_URL}/integridad` && req.method === 'GET') {
      return of(new HttpResponse({ status: 200, body: servidor.integridad() }));
    }
    if (url === BITACORA_URL && req.method === 'GET') {
      return of(new HttpResponse({ status: 200, body: servidor.consultar(req) }));
    }
    return next(req);
  };
}
