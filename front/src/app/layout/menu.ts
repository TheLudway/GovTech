import { Perfil, TODOS_LOS_PERFILES } from '../auth/perfiles';

export interface ItemMenu {
  ruta: string;
  titulo: string;
  icono: string;
  perfiles: Perfil[];
  descripcion: string;
  estado: 'disponible' | 'en-construccion';
  /** Pieza del sistema según RETO.md (1 a 6). */
  pieza?: number;
  /** Validaciones que hará el módulo. */
  validaciones?: string[];
  fuente?: string;
}

export interface SeccionMenu {
  titulo: string;
  items: ItemMenu[];
}

export const MENU: SeccionMenu[] = [
  {
    titulo: 'General',
    items: [
      {
        ruta: 'panel',
        titulo: 'Panel',
        icono: 'bi-grid-1x2',
        perfiles: TODOS_LOS_PERFILES,
        descripcion: 'Resumen del ciclo de control previo.',
        estado: 'disponible',
      },
    ],
  },
  {
    titulo: 'Control previo',
    items: [
      {
        ruta: 'emergencias',
        titulo: 'Emergencias',
        icono: 'bi-exclamation-octagon',
        perfiles: ['coordinador', 'actor', 'auditor'],
        descripcion: 'Consulta las emergencias de trabajo vinculadas a la API de procesos.',
        estado: 'disponible',
      },
      {
        ruta: 'procesos',
        titulo: 'Procesos de emergencia',
        icono: 'bi-clipboard2-pulse',
        perfiles: ['coordinador', 'actor', 'auditor'],
        descripcion:
          'Procesos de SECOP clasificados como emergencia, con el control previo de cada oferente.',
        estado: 'en-construccion',
        pieza: 3,
        fuente: 'API del equipo (GET /api/emergencia/procesos)',
        validaciones: [
          'Clasificación del proceso: CONFIRMADO, PROBABLE o POR_CONFIRMAR',
          'Oferente único',
          'Contratación directa sin justificación',
          'Plazo de ofertas muy corto',
          'Adjudicado con alertas',
          'Ofertas aún cerradas (sobres sellados)',
        ],
      },
      {
        ruta: 'proveedores',
        titulo: 'Proveedores',
        icono: 'bi-shield-check',
        perfiles: ['coordinador', 'actor', 'proveedor'],
        descripcion: 'Inscripción y validación de proveedores antes de que reciban una asignación.',
        estado: 'en-construccion',
        pieza: 3,
        fuente: 'Croma: RUES, SECOP, PEP, Supersociedades',
        validaciones: [
          'Matrícula RUES activa y renovada',
          'Empresa creada después del sismo: tope reducido',
          'Actividad (CIIU) coherente con el rubro',
          'Experiencia previa en SECOP',
          'Sanciones en SECOP',
          'Representante legal PEP o vinculado',
          'Oferentes vinculados entre sí',
        ],
      },
      {
        ruta: 'rubros',
        titulo: 'Rubros y topes',
        icono: 'bi-pie-chart',
        perfiles: ['coordinador', 'auditor'],
        descripcion: 'Busca la emergencia en la API, vincúlala y configura su bolsa, porcentajes y topes.',
        estado: 'disponible',
        pieza: 2,
        validaciones: [
          'La suma de porcentajes no supera el 100 %',
          'Tope del rubro = Bolsa Total × porcentaje',
          'Un rubro en Sobre Tope bloquea nuevas asignaciones',
          'Cada cambio de porcentaje queda en la bitácora',
        ],
      },
    ],
  },
  {
    titulo: 'Ejecución',
    items: [
      {
        ruta: 'asignaciones',
        titulo: 'Asignaciones',
        icono: 'bi-cash-stack',
        perfiles: ['coordinador', 'actor'],
        descripcion: 'Reservas de recursos hacia un proveedor validado, con cupo dinámico.',
        estado: 'en-construccion',
        pieza: 4,
        validaciones: [
          'No supera el cupo disponible del rubro',
          'No supera el saldo disponible del actor',
          'Proveedor validado y dentro de su tope individual',
          'Alerta de sobrecosto frente a contratos similares en SECOP',
        ],
      },
      {
        ruta: 'facturas',
        titulo: 'Facturas y recibidos',
        icono: 'bi-receipt',
        perfiles: ['coordinador', 'actor', 'proveedor', 'auditor'],
        descripcion: 'Factura electrónica verificada ante la DIAN y constancia de recibido.',
        estado: 'en-construccion',
        pieza: 5,
        fuente: 'Croma: DIAN por CUFE',
        validaciones: [
          'El CUFE existe en la DIAN',
          'Emisor = proveedor validado; receptor = actor',
          'Total facturado ≤ monto asignado',
          'Factura duplicada (mismo CUFE)',
          'Constancia de recibido antes del giro',
        ],
      },
    ],
  },
  {
    titulo: 'Seguimiento',
    items: [
      {
        ruta: 'cuadre',
        titulo: 'Cuadre por rubro',
        icono: 'bi-bar-chart-line',
        perfiles: ['coordinador', 'auditor'],
        descripcion: 'Lo facturado frente a lo asignado y al tope de cada rubro, al instante.',
        estado: 'en-construccion',
        pieza: 6,
        validaciones: [
          'Facturado ≤ asignado ≤ tope en cada rubro',
          'Alerta inmediata ante cualquier diferencia',
        ],
      },
      {
        ruta: 'revision',
        titulo: 'Revisión humana',
        icono: 'bi-person-check',
        perfiles: ['coordinador'],
        descripcion: 'Casos que la revisión automática no puede resolver con certeza.',
        estado: 'en-construccion',
        validaciones: [
          'Oferentes en PENDIENTE_REVISION_HUMANA',
          'Procesos POR_CONFIRMAR de valor alto',
          'Fuente caída: verificación manual con evidencia (ADR 0004)',
        ],
      },
      {
        ruta: 'bitacora',
        titulo: 'Bitácora',
        icono: 'bi-journal-text',
        perfiles: ['coordinador', 'auditor'],
        descripcion: 'Registro de solo anexado de cada cambio (ADR 0002).',
        estado: 'disponible',
        validaciones: [
          'Cambios de topes y porcentajes',
          'Asignaciones, excepciones y facturas',
          'Accesos a documentos protegidos',
        ],
      },
    ],
  },
  {
    titulo: 'Herramientas',
    items: [
      {
        ruta: 'empresas',
        titulo: 'Explorar empresas',
        icono: 'bi-buildings',
        perfiles: TODOS_LOS_PERFILES,
        descripcion: 'Empresas que reportan a Supersociedades, vía Croma.',
        estado: 'disponible',
        fuente: 'Croma: Supersociedades',
      },
      {
        ruta: 'configuracion',
        titulo: 'Configuración',
        icono: 'bi-gear',
        perfiles: TODOS_LOS_PERFILES,
        descripcion: 'Llave de Croma y datos de la sesión.',
        estado: 'disponible',
      },
    ],
  },
];

export const ITEMS_MENU: ItemMenu[] = MENU.flatMap((s) => s.items);

export function itemMenu(ruta: string): ItemMenu {
  const item = ITEMS_MENU.find((i) => i.ruta === ruta);
  if (!item) throw new Error(`No hay ítem de menú para "${ruta}"`);
  return item;
}

/** Menú filtrado: solo secciones e ítems que el perfil puede ver. */
export function menuPara(perfil: Perfil): SeccionMenu[] {
  return MENU.map((s) => ({ ...s, items: s.items.filter((i) => i.perfiles.includes(perfil)) })).filter(
    (s) => s.items.length > 0,
  );
}
