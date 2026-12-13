// Perfiles de GLOSSARY.md y ADR 0005.

export type Perfil = 'coordinador' | 'actor' | 'proveedor' | 'auditor';

export interface InfoPerfil {
  nombre: string;
  descripcion: string;
  icono: string;
}

export const PERFILES: Record<Perfil, InfoPerfil> = {
  coordinador: {
    nombre: 'Coordinador',
    descripcion: 'Conduce la respuesta (UNGRD o consejo territorial). Define rubros y topes y resuelve la revisión humana.',
    icono: 'bi-diagram-3',
  },
  actor: {
    nombre: 'Actor',
    descripcion: 'Entidad pública, Fondo Milagro, ONG o privado que compromete y ejecuta recursos.',
    icono: 'bi-building-check',
  },
  proveedor: {
    nombre: 'Proveedor',
    descripcion: 'Empresa que se inscribe, se valida y factura bienes o servicios de la emergencia.',
    icono: 'bi-truck',
  },
  auditor: {
    nombre: 'Auditor',
    descripcion: 'Organismo de control. Consulta trazabilidad y bitácora según su alcance, sin decidir.',
    icono: 'bi-eye',
  },
};

export const TODOS_LOS_PERFILES = Object.keys(PERFILES) as Perfil[];
