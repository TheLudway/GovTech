// Catálogo de rubros: qué categorías de gasto existen. No contiene dinero ni porcentajes.

import { Evaluacion } from './rubros.domain';

export type EstadoCatalogo = 'ACTIVO' | 'INACTIVO';

export interface RubroCatalogo {
  /** RUB-XXX. Único y no modificable. */
  codigo: string;
  nombre: string;
  descripcion: string;
  estado: EstadoCatalogo;
  creadoPor: string;
  creadoEn: string;
}

export interface DatosRubro {
  codigo: string;
  nombre: string;
  descripcion: string;
}

const CODIGO = /^RUB-[A-Z0-9]{2,12}$/;

function validarNombre(catalogo: RubroCatalogo[], nombre: string, excluirCodigo?: string): string[] {
  const n = nombre.trim();
  if (n.length < 3 || n.length > 60) return ['El nombre debe tener entre 3 y 60 caracteres.'];
  const repetido = catalogo.some(
    (r) => r.codigo !== excluirCodigo && r.nombre.trim().toLowerCase() === n.toLowerCase(),
  );
  return repetido ? [`Ya existe un rubro llamado "${n}".`] : [];
}

function validarDescripcion(descripcion: string): string[] {
  return descripcion.trim().length > 200 ? ['La descripción admite máximo 200 caracteres.'] : [];
}

export function validarNuevoRubro(catalogo: RubroCatalogo[], d: DatosRubro): Evaluacion {
  const errores: string[] = [];
  if (!CODIGO.test(d.codigo)) {
    errores.push('El código debe tener la forma RUB-XXXX (2 a 12 letras o números).');
  } else if (catalogo.some((r) => r.codigo === d.codigo)) {
    errores.push(`Ya existe un rubro con el código ${d.codigo}.`);
  }
  errores.push(...validarNombre(catalogo, d.nombre), ...validarDescripcion(d.descripcion));
  return { errores, advertencias: [] };
}

export function validarEdicion(catalogo: RubroCatalogo[], d: DatosRubro): Evaluacion {
  const actual = catalogo.find((r) => r.codigo === d.codigo);
  if (!actual) return { errores: [`No existe el rubro ${d.codigo}.`], advertencias: [] };
  const errores = [...validarNombre(catalogo, d.nombre, d.codigo), ...validarDescripcion(d.descripcion)];
  if (!errores.length && actual.nombre === d.nombre.trim() && actual.descripcion === d.descripcion.trim()) {
    errores.push('No hay cambios.');
  }
  return { errores, advertencias: [] };
}

/** @param emergenciasQueLoUsan nombres de las emergencias donde el rubro está asociado. */
export function validarCambioEstado(
  catalogo: RubroCatalogo[],
  codigo: string,
  nuevo: EstadoCatalogo,
  emergenciasQueLoUsan: string[],
): Evaluacion {
  const actual = catalogo.find((r) => r.codigo === codigo);
  if (!actual) return { errores: [`No existe el rubro ${codigo}.`], advertencias: [] };
  if (actual.estado === nuevo) return { errores: [`El rubro ya está ${nuevo.toLowerCase()}.`], advertencias: [] };
  const advertencias =
    nuevo === 'INACTIVO' && emergenciasQueLoUsan.length
      ? [
          `Sigue asociado en: ${emergenciasQueLoUsan.join(', ')}. Esas configuraciones no cambian; ` +
            'solo impide asociarlo a nuevas.',
        ]
      : [];
  return { errores: [], advertencias };
}
