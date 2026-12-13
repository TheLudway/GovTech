import {
  Compromiso,
  ConfigPresupuestal,
  RESERVA,
  SolicitudExcepcion,
  aPuntosBasicos,
  aplicarCambioCompromiso,
  bolsaTotal,
  calcularLinea,
  calcularLineas,
  esEstadoV1,
  resumen,
  tope,
  validarAnulacion,
  validarAsociacion,
  validarModificacion,
  validarQuitar,
  validarReasignacion,
  validarVerificacion,
} from './rubros.domain';

function comp(id: string, monto: number, estado: Compromiso['estado']): Compromiso {
  return { id, aportante: `Aportante ${id}`, monto, estado, registradoPor: 'x', registradoEn: '2026-08-20' };
}

/** Bolsa verificada de 1.000.000; un compromiso PRESENTADO de 500.000 no suma. */
const base: ConfigPresupuestal = {
  emergenciaId: 'EMG-1',
  compromisos: [comp('C1', 600_000, 'VERIFICADO'), comp('C2', 400_000, 'VERIFICADO'), comp('C3', 500_000, 'PRESENTADO')],
  lineas: [
    { codigo: 'RUB-AGUA', porcentajePb: 4000, asignado: 300_000 },
    { codigo: 'RUB-ALOJ', porcentajePb: 3000, asignado: 280_000 },
  ],
  excepcion: null,
};
const catalogo = [
  { codigo: 'RUB-AGUA', estado: 'ACTIVO' as const },
  { codigo: 'RUB-ALOJ', estado: 'ACTIVO' as const },
  { codigo: 'RUB-EDU', estado: 'ACTIVO' as const },
  { codigo: 'RUB-OLD', estado: 'INACTIVO' as const },
];
const exc = (j = 'Ampliación autorizada por el comité nacional', confirmada = true): SolicitudExcepcion => ({
  usar: true,
  justificacion: j,
  confirmada,
});

describe('Bolsa Total desde compromisos', () => {
  it('solo suman los VERIFICADOS; PRESENTADOS no suman; ANULADOS dejan de sumar', () => {
    expect(bolsaTotal(base.compromisos)).toBe(1_000_000);
    const anulado = aplicarCambioCompromiso(base, 'C2', { estado: 'ANULADO' });
    expect(bolsaTotal(anulado.compromisos)).toBe(600_000);
    const verificado = aplicarCambioCompromiso(base, 'C3', { estado: 'VERIFICADO' });
    expect(bolsaTotal(verificado.compromisos)).toBe(1_500_000);
    expect(resumen(base)).toMatchObject({ bolsaTotal: 1_000_000, presentado: 500_000, compromisosVerificados: 2 });
  });

  it('solo se verifica un PRESENTADO y no se anula dos veces', () => {
    expect(validarVerificacion(base, 'C3').errores).toEqual([]);
    expect(validarVerificacion(base, 'C1').errores[0]).toContain('PRESENTADO');
    const anulado = aplicarCambioCompromiso(base, 'C2', { estado: 'ANULADO' });
    expect(validarAnulacion(anulado, 'C2').errores[0]).toContain('ya está anulado');
  });
});

describe('tope, cupo y estado', () => {
  it('tope = bolsa × %, cupo = tope − asignado, en pesos enteros', () => {
    expect(tope(1_000_000, 2500)).toBe(250_000);
    expect(tope(1_000_001, 3333)).toBe(333_300);
    expect(tope(9_000_000_000_000_000, 10_000)).toBe(9_000_000_000_000_000);
    const [agua] = calcularLineas(base);
    expect(agua).toMatchObject({ tope: 400_000, cupo: 100_000, estado: 'DENTRO_DEL_TOPE', cercaDelTope: false });
  });

  it('marca "cerca del tope" (amarillo) al llegar al 90 % y sigue DENTRO_DEL_TOPE', () => {
    const aloj = calcularLinea(1_000_000, base.lineas[1]); // 280.000 de 300.000 = 93 %
    expect(aloj).toMatchObject({ estado: 'DENTRO_DEL_TOPE', cercaDelTope: true });
    expect(calcularLinea(1_000_000, { ...base.lineas[1], asignado: 269_999 }).cercaDelTope).toBe(false);
    expect(calcularLinea(1_000_000, { ...base.lineas[1], asignado: 270_000 }).cercaDelTope).toBe(true);
  });

  it('si la bolsa baja, recalcula los topes y marca SOBRE_TOPE conservando lo asignado', () => {
    const c = aplicarCambioCompromiso(base, 'C2', { estado: 'ANULADO' }); // bolsa 600.000
    const [agua, aloj] = calcularLineas(c);
    expect(agua).toMatchObject({ tope: 240_000, asignado: 300_000, cupo: 0, exceso: 60_000, estado: 'SOBRE_TOPE' });
    expect(aloj).toMatchObject({ tope: 180_000, asignado: 280_000, estado: 'SOBRE_TOPE' });
    expect(resumen(c).rubrosSobreTope).toBe(2);
  });

  it('anular un compromiso verificado avisa qué rubros pasan a SOBRE_TOPE', () => {
    const ev = validarAnulacion(base, 'C2');
    expect(ev.errores).toEqual([]);
    expect(ev.advertencias.join(' ')).toContain('RUB-AGUA quedará SOBRE TOPE');
    expect(validarAnulacion(base, 'C3').advertencias[0]).toContain('No sumaba');
  });

  it('convierte porcentajes escritos a puntos básicos sin errores de coma flotante', () => {
    expect(aPuntosBasicos(12.5)).toBe(1250);
    expect(aPuntosBasicos(0.1 + 0.2)).toBe(30);
  });
});

describe('suma de porcentajes ≤ 100 % y excepción', () => {
  it('rechaza pasar de 100 % sin excepción', () => {
    const ev = validarAsociacion(base, catalogo, { codigo: 'RUB-EDU', porcentajePb: 3001, asignado: 0 });
    expect(ev.requiereExcepcion).toBe(true);
    expect(ev.errores[0]).toContain('100,01 %');
    expect(validarAsociacion(base, catalogo, { codigo: 'RUB-EDU', porcentajePb: 3000, asignado: 0 }).errores).toEqual([]);
  });

  it('la excepción exige justificación y confirmación del Coordinador', () => {
    const d = { codigo: 'RUB-EDU', porcentajePb: 3500, asignado: 0 };
    expect(validarAsociacion(base, catalogo, d, exc('corta')).errores.join()).toContain('Justifica');
    expect(validarAsociacion(base, catalogo, d, exc(undefined, false)).errores.join()).toContain('Confirma');
    const ok = validarAsociacion(base, catalogo, d, exc());
    expect(ok.errores).toEqual([]);
    expect(ok.advertencias[0]).toContain('excepción permanente');
  });

  it('bajar una suma que ya pasa de 100 % no pide excepción', () => {
    const excedida = { ...base, lineas: [...base.lineas, { codigo: 'RUB-EDU', porcentajePb: 4000, asignado: 0 }] };
    const ev = validarModificacion(excedida, 'RUB-EDU', { porcentajePb: 3500, asignado: 0 });
    expect(ev).toMatchObject({ errores: [], requiereExcepcion: false });
  });
});

describe('asociar y modificar rubros', () => {
  it('asocia solo rubros activos del catálogo, una vez, con asignado ≤ tope', () => {
    expect(validarAsociacion(base, catalogo, { codigo: 'RUB-OLD', porcentajePb: 100, asignado: 0 }).errores[0]).toContain('inactivo');
    expect(validarAsociacion(base, catalogo, { codigo: 'RUB-AGUA', porcentajePb: 100, asignado: 0 }).errores[0]).toContain('ya está asociado');
    expect(validarAsociacion(base, catalogo, { codigo: 'RUB-EDU', porcentajePb: 1000, asignado: 100_001 }).errores[0]).toContain('supera el tope');
  });

  it('en SOBRE_TOPE bloquea aumentar lo asignado y permite reducirlo o subir el %', () => {
    const c = aplicarCambioCompromiso(base, 'C2', { estado: 'ANULADO' }); // AGUA: tope 240.000, asignado 300.000
    expect(validarModificacion(c, 'RUB-AGUA', { porcentajePb: 4000, asignado: 300_001 }).errores[0]).toContain('no se puede aumentar');
    expect(validarModificacion(c, 'RUB-AGUA', { porcentajePb: 9000, asignado: 310_000 }).errores[0]).toContain('no se puede aumentar');

    const reducir = validarModificacion(c, 'RUB-AGUA', { porcentajePb: 4000, asignado: 250_000 });
    expect(reducir.errores).toEqual([]);
    expect(reducir.advertencias[0]).toContain('Sigue SOBRE TOPE');

    const subirPct = validarModificacion(c, 'RUB-AGUA', { porcentajePb: 5000, asignado: 300_000 });
    expect(subirPct.errores).toEqual([]);
    expect(subirPct.advertencias.join()).toContain('DENTRO DEL TOPE');
  });

  it('no deja bajar el % por debajo de lo asignado en un rubro que estaba dentro del tope', () => {
    const ev = validarModificacion(base, 'RUB-AGUA', { porcentajePb: 2000, asignado: 300_000 });
    expect(ev.errores[0]).toContain('Reduce primero el valor asignado');
  });

  it('dentro del tope, aumentar lo asignado no puede pasar del tope', () => {
    expect(validarModificacion(base, 'RUB-AGUA', { porcentajePb: 4000, asignado: 400_000 }).errores).toEqual([]);
    expect(validarModificacion(base, 'RUB-AGUA', { porcentajePb: 4000, asignado: 400_001 }).errores[0]).toContain('supera el tope');
  });

  it('reasigna puntos sin dejar el origen sobre tope y solo quita rubros sin asignado', () => {
    expect(validarReasignacion(base, RESERVA, 'RUB-AGUA', 3000).errores).toEqual([]);
    expect(validarReasignacion(base, RESERVA, 'RUB-AGUA', 3001).errores[0]).toContain('solo tiene 30 %');
    expect(validarReasignacion(base, 'RUB-AGUA', 'RUB-ALOJ', 1500).errores[0]).toContain('por debajo de lo asignado');
    expect(validarQuitar(base, 'RUB-AGUA').errores[0]).toContain('Reduce el valor asignado a 0');
  });
});

describe('modelo anterior (v1)', () => {
  it('reconoce el formato v1 válido', () => {
    expect(esEstadoV1({ bolsaTotal: 1, rubros: [{ id: 'RUB-A', nombre: 'A', descripcion: '', porcentajePb: 100, asignado: 0 }] })).toBe(true);
    expect(esEstadoV1({ bolsaTotal: 'x', rubros: [] })).toBe(false);
    expect(esEstadoV1(null)).toBe(false);
  });
});
