import { EntradaBitacora, HASH_INICIAL, NuevaEntrada, anexar, jsonEstable, verificarCadena } from './bitacora';

function entrada(n: number): NuevaEntrada {
  return {
    fecha: `2026-08-1${n}T00:00:00.000Z`,
    usuario: 'Ana',
    perfil: 'Coordinador',
    tipo: 'RUBRO_PORCENTAJE_CAMBIADO',
    descripcion: `Cambio ${n}`,
    motivo: 'Motivo de prueba',
    datos: { n },
  };
}

async function cadena(n: number): Promise<EntradaBitacora[]> {
  const c: EntradaBitacora[] = [];
  for (let i = 1; i <= n; i++) c.push(await anexar(c, entrada(i)));
  return c;
}

describe('bitácora de solo anexado', () => {
  it('enlaza cada entrada con el hash de la anterior', async () => {
    const c = await cadena(3);
    expect(c.map((e) => e.seq)).toEqual([1, 2, 3]);
    expect(c[0].hashPrevio).toBe(HASH_INICIAL);
    expect(c[1].hashPrevio).toBe(c[0].hash);
    expect(c[2].hashPrevio).toBe(c[1].hash);
    expect(c[0].hash).toMatch(/^[0-9a-f]{64}$/);
    expect(await verificarCadena(c)).toEqual({ integra: true });
  });

  it('detecta una entrada editada', async () => {
    const c = await cadena(3);
    c[1] = { ...c[1], motivo: 'Motivo cambiado después' };
    expect(await verificarCadena(c)).toEqual({ integra: false, seqAlterada: 2 });
  });

  it('detecta una entrada borrada', async () => {
    const c = await cadena(3);
    c.splice(1, 1);
    expect((await verificarCadena(c)).integra).toBe(false);
  });

  it('el hash no depende del orden de las claves', () => {
    expect(jsonEstable({ b: 1, a: { d: 2, c: 3 } })).toBe(jsonEstable({ a: { c: 3, d: 2 }, b: 1 }));
  });
});
