import { HttpClient, HttpErrorResponse, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, firstValueFrom } from 'rxjs';
import { AuthService } from '../auth/auth.service';
import { ErrorDeValidacion } from '../comun';
import {
  DecisionRevision,
  EstadoValidacion,
  PoliticaTope,
  ResolucionRegimen,
  SolicitudValidacion,
  ValidacionProveedor,
  documentoLimpio,
} from './control-previo';

/** Ruta del proxy de desarrollo (proxy.conf.mjs) hacia la API del equipo. */
export const CONTROL_PREVIO_URL = '/api/control-previo';

/**
 * Cliente de Control Previo del backend. El backend decide el Estado de Validación y escribe
 * cada resolución en la Bitácora unificada; aquí no se calcula ni se guarda nada.
 */
@Injectable({ providedIn: 'root' })
export class ControlPrevioService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);

  listar(filtros: { estados?: EstadoValidacion[]; emergenciaId?: string | null } = {}): Promise<ValidacionProveedor[]> {
    let params = new HttpParams();
    for (const e of filtros.estados ?? []) params = params.append('estado', e);
    if (filtros.emergenciaId) params = params.set('emergencia_id', filtros.emergenciaId);
    return this.pedir('No se pudieron leer las validaciones', this.http.get<ValidacionProveedor[]>(`${CONTROL_PREVIO_URL}/validaciones`, { params }));
  }

  obtener(id: string): Promise<ValidacionProveedor> {
    return this.pedir('No se pudo leer la validación', this.http.get<ValidacionProveedor>(`${CONTROL_PREVIO_URL}/validaciones/${encodeURIComponent(id)}`));
  }

  /** Inicia la validación: el backend fija el régimen y deja la validación pendiente de verificar. */
  iniciar(s: SolicitudValidacion): Promise<ValidacionProveedor> {
    const doc = documentoLimpio(s.documento);
    const cuerpo = {
      proveedor_id: `PROV-${doc}`,
      proveedor_documento: doc,
      proveedor_nombre: s.nombre.trim(),
      responsable: this.responsable(),
      contexto: {
        emergencia_id: s.emergenciaId,
        actor_id: this.auth.usuario()?.organizacion || 'ACTOR',
        actor_tipo: s.actorTipo,
        origen_fondos: s.origenFondos,
        proposito_gasto: s.proposito.trim(),
        rubro_id: s.rubroId,
        modalidad: s.modalidad,
        regimen_declarado: s.regimen,
        fundamento_regimen: s.fundamento.trim() || null,
      },
    };
    return this.pedir('No se pudo iniciar la validación', this.http.post<ValidacionProveedor>(`${CONTROL_PREVIO_URL}/validaciones`, cuerpo));
  }

  /** RUES, RUP, falsedad e inhabilidades. */
  verificarLegal(id: string, tieneRup: boolean | null): Promise<ValidacionProveedor> {
    return this.pedir(
      'No se pudo hacer la verificación legal',
      this.http.post<ValidacionProveedor>(`${CONTROL_PREVIO_URL}/validaciones/${encodeURIComponent(id)}/verificar-legal`, {
        tiene_rup: tieneRup,
        responsable: this.responsable(),
      }),
    );
  }

  /** Trayectoria en SECOP, sanciones, PEP y señales de riesgo. */
  evaluarTrayectoria(
    id: string,
    s: Pick<SolicitudValidacion, 'inscripcionTardia' | 'ciiuIncongruente' | 'posibleConflicto'>,
  ): Promise<ValidacionProveedor> {
    return this.pedir(
      'No se pudo evaluar la trayectoria',
      this.http.post<ValidacionProveedor>(`${CONTROL_PREVIO_URL}/validaciones/${encodeURIComponent(id)}/evaluar-trayectoria`, {
        inscripcion_tardia: s.inscripcionTardia,
        ciiu_incongruente: s.ciiuIncongruente,
        posible_conflicto_interes: s.posibleConflicto,
        responsable: this.responsable(),
      }),
    );
  }

  resolverRevision(id: string, d: DecisionRevision): Promise<ValidacionProveedor> {
    return this.pedir(
      'No se pudo registrar la decisión',
      this.http.post<ValidacionProveedor>(
        `${CONTROL_PREVIO_URL}/validaciones/${encodeURIComponent(id)}/resolver-revision-humana`,
        {
          responsable: this.responsable(),
          decision: d.decision,
          motivo: d.motivo.trim(),
          evidencia_ref: d.evidenciaRef.trim(),
          criterio_tope_reducido: d.decision === 'VALIDADO CON TOPE REDUCIDO' ? d.criterioTopeReducido : null,
          confirmar_inhabilidad_o_falsedad: d.decision === 'RECHAZADO' && d.confirmarInhabilidad,
        },
        { headers: this.rol() },
      ),
    );
  }

  resolverRegimen(id: string, r: ResolucionRegimen): Promise<ValidacionProveedor> {
    return this.pedir(
      'No se pudo resolver el régimen',
      this.http.post<ValidacionProveedor>(
        `${CONTROL_PREVIO_URL}/validaciones/${encodeURIComponent(id)}/resolver-regimen`,
        {
          responsable: this.responsable(),
          regimen_aplicable: r.regimen,
          fundamento: r.fundamento.trim(),
          motivo: r.motivo.trim(),
          evidencia_ref: r.evidenciaRef.trim(),
        },
        { headers: this.rol() },
      ),
    );
  }

  listarPoliticas(): Promise<PoliticaTope[]> {
    return this.pedir('No se pudieron leer las políticas de tope', this.http.get<PoliticaTope[]>(`${CONTROL_PREVIO_URL}/politicas-tope`));
  }

  registrarPolitica(p: Omit<PoliticaTope, 'responsable'>): Promise<PoliticaTope> {
    return this.pedir(
      'No se pudo registrar la política',
      this.http.post<PoliticaTope>(`${CONTROL_PREVIO_URL}/politicas-tope`, { ...p, responsable: this.responsable() }, { headers: this.rol() }),
    );
  }

  private responsable(): string {
    const f = this.auth.firma();
    return `${f.usuario} · ${f.perfil}`;
  }

  /** El backend restringe las resoluciones al rol COORDINADOR. */
  private rol(): HttpHeaders {
    const perfil = this.auth.usuario()?.perfil;
    const rol = perfil === 'coordinador' ? 'COORDINADOR' : perfil === 'auditor' ? 'AUDITOR' : 'ACTOR';
    return new HttpHeaders({ 'X-Usuario-Rol': rol });
  }

  private async pedir<T>(contexto: string, peticion: Observable<T>): Promise<T> {
    try {
      return await firstValueFrom(peticion);
    } catch (e) {
      throw new ErrorDeValidacion([`${contexto}: ${motivoError(e)}`]);
    }
  }
}

export function motivoError(e: unknown): string {
  if (!(e instanceof HttpErrorResponse)) return 'error inesperado.';
  if (e.status === 0) return 'no hay conexión con la API.';
  if (e.status >= 200 && e.status < 300) return 'la API respondió con una página en lugar de datos (reinicia "npm start").';
  const detalle = (e.error as { detail?: unknown } | null)?.detail;
  if (typeof detalle === 'string') return `${detalle}`;
  if (Array.isArray(detalle)) {
    return detalle.map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(-1)[0] ?? ''}: ${d.msg ?? ''}`).join('; ');
  }
  if (e.status === 404) return 'la API no tiene este endpoint (¿backend sin actualizar?).';
  if (e.status === 403) return 'tu perfil no puede hacer esta operación.';
  return `error ${e.status}.`;
}
