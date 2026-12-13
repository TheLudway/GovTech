// Solo para pruebas: respuesta real de GET /api/emergencia/procesos?busqueda=inundacion.
import { ListadoProcesosEmergenciaResponse, ProcesoEmergenciaItemDTO } from './emergencia-api.service';

export function procesoInundacion(extra: Partial<ProcesoEmergenciaItemDTO> = {}): ProcesoEmergenciaItemDTO {
  return {
    id: 'secop_ii:CO1.REQ.11430005',
    plataforma: 'secop_ii',
    notice_uid: 'CO1.NTC.11281678',
    referencia: '9677-PAAL001-1328-2022',
    url_secop: 'https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID=CO1.NTC.11281678',
    entidad: {
      nombre: 'FIDUCIARIA LA PREVISORA S.A.- FIDUPREVISORA S.A.',
      nit: '860525148',
      departamento: 'Distrito Capital de Bogotá',
      municipio: 'Bogotá',
    },
    objeto:
      'AUNAR ESFUERZOS TÉCNICOS; ADMINISTRATIVOS; FINANCIEROS Y JURÍDICOS PARA LA CONSTRUCCIÓN DE OBRAS DE MITIGACIÓN DEL RIESGO POR INUNDACIÓN; DESPLAZAMIENTO; MOVIMIENTOS EN MASA EN EL MUNICIPIO DE DOSQUEB',
    descripcion:
      'AUNAR ESFUERZOS TÉCNICOS, ADMINISTRATIVOS, FINANCIEROS Y JURÍDICOS PARA LA CONSTRUCCIÓN DE OBRAS DE MITIGACIÓN DEL RIESGO POR INUNDACIÓN, DESPLAZAMIENTO, MOVIMIENTOS EN MASA EN EL MUNICIPIO DE DOSQUEBRADAS RISARALDA, EN EL MARCO DE LOS DECRETOS DE CALAMIDAD PÚBLICA, RETORNO A LA NORMALIDAD Y PLAN DE ACCIÓN ESPECIFICO (PAE), EXPEDIDOS POR EL MUNICIPIO',
    modalidad: 'Contratación régimen especial',
    justificacion_modalidad: 'Regla aplicable',
    unspsc_code: 'V1.72141000',
    valor_base_cop: 19_864_779_545,
    estado_proceso: 'Publicado',
    estado_apertura: 'Abierto',
    adjudicado: false,
    fecha_publicacion: '2026-11-25',
    fecha_cierre_ofertas: null,
    clasificacion_emergencia: {
      nivel: 'CONFIRMADO',
      puntaje: 90,
      metodo: 'HEURISTICA_NORMATIVA_Y_TEXTO',
      rubro_sugerido: { id: 'RUB-ALOJ', nombre: 'Alojamiento Temporal e Infraestructura' },
      evidencias: ['Mención a Plan de Acción Específico (PAE)', 'Mención a calamidad pública'],
    },
    bidders_resumen: { estado_sobres: 'OFERTAS_ABIERTAS', proveedores_respondientes_reportados: 0 },
    ...extra,
  };
}

export function listadoInundacion(items = [procesoInundacion()]): ListadoProcesosEmergenciaResponse {
  return {
    as_of: '2026-12-12T10:08:31.575Z',
    resumen: { total_procesos: items.length, monto_estimado_total_cop: 19_864_779_545, confirmados: 1, probables: 0, por_confirmar: 0 },
    items,
  };
}
