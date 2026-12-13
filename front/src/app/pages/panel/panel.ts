import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../auth/auth.service';
import { PERFILES } from '../../auth/perfiles';
import { ITEMS_MENU, ItemMenu } from '../../layout/menu';

interface Paso {
  numero: number;
  titulo: string;
  descripcion: string;
  item?: ItemMenu;
}

/** Las seis piezas del sistema según RETO.md. */
const PIEZAS: Omit<Paso, 'item'>[] = [
  { numero: 1, titulo: 'Actores registrados', descripcion: 'Perfil institucional y presupuesto comprometido con respaldo verificable.' },
  { numero: 2, titulo: 'Rubros y topes', descripcion: 'Porcentaje máximo de cada rubro, reasignable con registro.' },
  { numero: 3, titulo: 'Proveedores validados', descripcion: 'Existencia legal, experiencia y antecedentes antes de asignar.' },
  { numero: 4, titulo: 'Asignación con cupo', descripcion: 'Cada asignación descuenta del cupo; si se llena, se bloquea.' },
  { numero: 5, titulo: 'Factura y recibido', descripcion: 'Factura verificable ante la DIAN y constancia de recibido.' },
  { numero: 6, titulo: 'Cuadre permanente', descripcion: 'Facturado ≤ asignado ≤ tope. Cualquier diferencia es alerta.' },
];

@Component({
  selector: 'app-panel',
  imports: [RouterLink],
  templateUrl: './panel.html',
})
export class PanelPage {
  protected readonly auth = inject(AuthService);

  protected readonly perfil = computed(() => {
    const u = this.auth.usuario();
    return u ? PERFILES[u.perfil] : null;
  });

  /** Cada pieza con el módulo que la implementa, si el perfil tiene acceso. */
  protected readonly pasos = computed<Paso[]>(() => {
    const perfil = this.auth.usuario()?.perfil;
    return PIEZAS.map((p) => ({
      ...p,
      item: ITEMS_MENU.find((i) => i.pieza === p.numero && !!perfil && i.perfiles.includes(perfil)),
    }));
  });

  protected readonly modulos = computed(() => {
    const perfil = this.auth.usuario()?.perfil;
    return ITEMS_MENU.filter((i) => i.ruta !== 'panel' && !!perfil && i.perfiles.includes(perfil));
  });
}
