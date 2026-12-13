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
        ruta: 'procesos',
        titulo: 'Procesos de emergencia',
        icono: 'bi-clipboard2-pulse',
        perfiles: ['coordinador', 'actor', 'auditor'],
        descripcion:
          'Procesos de SECOP clasificados como emergencia, con el control previo de cada oferente.',
        estado: 'disponible',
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
        estado: 'disponible',
        pieza: 3,
        fuente: 'API del equipo (/api/control-previo), con RUES, SECOP y PEP vía Croma',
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
        descripcion: 'Elige un registro de la API y reparte su bolsa en rubros con topes.',
        estado: 'disponible',
        pieza: 2,
        validaciones: [
          'La suma de porcentajes no supera el 100 %',
          'Tope del rubro = Bolsa Total × porcentaje',
          'Un rubro en Sobre Tope bloquea nuevas asignaciones',
          'Cada cambio de porcentaje queda en la bitácora',
        ],
      },
      {
        ruta: 'catalogo-rubros',
        titulo: 'Catálogo de rubros',
        icono: 'bi-collection',
        perfiles: ['coordinador', 'auditor'],
        descripcion: 'Rubros que existen, sin dinero. Cada emergencia asocia los que necesita.',
        estado: 'disponible',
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
        titulo: 'Prefacturas',
        icono: 'bi-receipt',
        perfiles: ['coordinador', 'actor', 'proveedor', 'auditor'],
        descripcion: 'El proveedor carga el PDF de su factura; el servicio la lee y la valida. Sin CUFE verificado sigue siendo prefactura.',
        estado: 'disponible',
        pieza: 5,
        fuente: 'API del equipo (POST /api/factura/procesar)',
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
        estado: 'disponible',
        validaciones: [
          'Proveedores en PENDIENTE DE REVISIÓN HUMANA, con decisión motivada (ADR 0007)',
          'Régimen contractual sin resolver o contradictorio',
          'Política versionada de tope individual',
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
