// Solo para pruebas: respuesta del ejemplo de Documentacion_Endpoint_Factura_API.md.
import { RespuestaProcesamiento } from './factura-api.service';

export function respuestaEjemplo(extra: Partial<RespuestaProcesamiento['resultado_validacion']> = {}, datos: Partial<RespuestaProcesamiento['datos_ocr']> = {}): RespuestaProcesamiento {
  return {
    datos_ocr: {
      nit_emisor: '800045276-1',
      razon_social_emisor: 'AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA',
      fecha_emision: '10/02/2022',
      monto_total: 8_128_180,
      concepto_o_rubro: 'Licencia de software IDEA',
      numero_factura: 'FE 107',
      cufe: 'NO_APLICABLE',
      departamento: 'BOGOTA',
      ...datos,
    },
    resultado_validacion: {
      decision_definitiva: 'APROBADO',
      motivo_decision: 'Compra validada: el proveedor pasó RUES, DIAN y los topes de SECOP.',
      pode_contratar_automaticamente: true,
      requiere_revision_coordinador: false,
      bloqueo_duro_legal: false,
      monto_aprobado_cop: 8_128_180,
      sobrecosto_pct: 0,
      observaciones: 'Proveedor aprobado y habilitado.',
      fuentes_consultadas: 3,
      ...extra,
    },
    tiempo_procesamiento_segundos: 0.06,
    metodo_procesamiento: 'ocr_groq_validacion_pipeline',
    fuentes_adicionales: null,
  };
}

/** Un PDF mínimo válido (empieza por %PDF). */
export function pdfDePrueba(nombre = 'FE-107.pdf', contenido = '%PDF-1.4 factura de prueba'): File {
  return new File([contenido], nombre, { type: 'application/pdf' });
}
