# Reto: Gasto de la emergencia con control previo

- **Evento:** GovTech Hackathon 2026, 12 y 13 de diciembre de 2026, Universidad del Rosario, Sede Claustro, Bogotá
- **Track:** Reconstrucción
- **Entidad:** PNUD · SIGOB
- **Jurado:** Tomás Orozco (PNUD · SIGOB), Juan Esteban Uribe Vásquez (Head of GovTech, ETB)
- **Fuente:** https://hack.usecroma.com/retos/gasto-de-la-emergencia

> **Pregunta del reto:** ¿Cómo poner en una misma plataforma el gasto de la emergencia de todos los actores, con reglas que se verifican antes de asignar recursos y no solo después?

Un sistema de respuesta a crisis que valida proveedores, respeta topes por rubro y cuadra cada peso con su factura y su recibido antes de que el dinero se gire.

## Cifras clave

- **$58,29 billones** en necesidades de financiación según el plan de acción
- **16** departamentos cubiertos por la emergencia económica
- **84 %** de los contratos del sismo identificados fueron directos
- **Más de $1 billón** en compromisos privados, por fuera de los registros del Estado

## Contexto

La respuesta al sismo del 10 de agosto involucra al mismo tiempo a decenas de actores: la UNGRD, gobernaciones y alcaldías, ministerios, organismos de cooperación, ONG y empresas privadas que donan, compran o ejecutan obras. Cada uno administra su propio presupuesto, sus propios proveedores y sus propios registros.

La declaratoria de emergencia económica cubre 16 departamentos, y el plan de acción específico aprobado en octubre estima necesidades por $58,29 billones. Buena parte de los recursos públicos se canaliza a través del Fondo Milagro, un patrimonio autónomo que se rige por el derecho privado.

El reto se plantea desde quien debe coordinar ese conjunto y responder por cómo se usan los recursos: qué se compró, a quién, a qué precio y para cubrir qué necesidad.

## Cómo se califica

| Criterio | Peso | Qué significa en este reto |
|---|---|---|
| Impacto público | 30 % | Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante. |
| Solución técnica | 25 % | Resuelve el punto difícil: el cupo es un porcentaje de un total que cambia con cada compromiso. Define cómo se recalcula y qué pasa con un rubro que queda por encima de su tope. |
| Innovación | 20 % | Valida antes de asignar, no después. Un tablero muestra lo ya ejecutado; aquí la regla impide gastar por fuera de lo acordado. |
| Viabilidad | 15 % | Complementa a SECOP y al régimen legal de contratación, simula las verificaciones ante DIAN y RUES que no admiten integración libre, y deja cada cambio de topes registrado y auditable. |
| Pitch | 10 % | Muestra el ciclo completo con datos: proveedor validado, rubro con tope, asignación, factura, recibido y la alerta que salta cuando algo no cuadra. |

Cada criterio se califica de 1 a 5. El resto de este documento está organizado por criterio.

## Impacto público (30 %)

> **Qué mira el jurado:** Resuelve un problema real del reto y de la ciudadanía. Demuestra que una compra con sobrecosto, un proveedor atípico o una factura duplicada se detiene antes de girar el dinero, y que el cuadre por rubro se ve al instante.

### El dolor

En una emergencia la urgencia justifica contratar rápido, y eso abre la puerta al fraude. Hoy no hay un lugar donde se vea todo el gasto de una emergencia: cada entidad reporta por su lado y los aportes privados se manejan por fuera del Estado.

- **Sobrecostos:** Compras por encima del precio de mercado.
- **Proveedores sin trayectoria:** Empresas que aparecen de la noche a la mañana.
- **Pagos sin soporte:** En los apoyos ya ejecutados, los registros no permiten saber qué se financió, quién lo ejecutó ni quiénes fueron los beneficiarios.
- **Gasto fuera de prioridad:** Recursos que terminan en rubros que no eran prioritarios, y gasto duplicado entre actores.

En emergencias anteriores (la pandemia, Providencia, los carrotanques de La Guajira) los sobrecostos, los faltantes y las facturas que no cuadraban salieron a la luz cuando el dinero ya se había girado. Pierde la población afectada, porque le llega menos ayuda, y pierden las entidades, que quedan expuestas a procesos fiscales y disciplinarios.

### A quién afecta

- Población afectada por el sismo
- Quien coordina la recuperación: la UNGRD o el consejo territorial de gestión del riesgo
- Entidades públicas que ejecutan recursos de la emergencia
- Privados, ONG y cooperantes que aportan
- Organismos de control

### Métricas de éxito

| Métrica | Hoy | Meta |
|---|---|---|
| Porcentaje del gasto asociado a un proveedor validado, un rubro aprobado, una factura y un recibido | No se mide. Los contratos del sismo no tienen un identificador común en SECOP. | 100 % del gasto registrado en la plataforma |
| Tiempo para saber cuánto se ha ejecutado por rubro frente al total comprometido | Indeterminado. Tres meses después del sismo, los datos públicos no permiten saber en qué se usó parte de los apoyos. | Inmediato, con cada registro |

## Solución técnica (25 %)

> **Qué mira el jurado:** Funciona, está bien construida y usa IA y datos con criterio. Resuelve el punto difícil: el cupo es un porcentaje de un total que cambia con cada compromiso. Define cómo se recalcula y qué pasa con un rubro que queda por encima de su tope.

### Solución esperada

La entidad propone un sistema de respuesta a crisis que ponga en una misma plataforma el gasto público de la emergencia y el de los demás actores que se sumen. La inteligencia artificial entra en:

- Extraer los datos de documentos de inscripción y facturas, para que nadie tenga que digitarlos.
- Comparar valores con contratos similares en SECOP y alertar sobre sobrecostos.
- Detectar facturas duplicadas y proveedores atípicos, como empresas creadas hace poco o cuya actividad no tiene que ver con lo que venden.
- Deseable: saber qué entidad atiende qué necesidad en qué municipio, para que dos actores no compren lo mismo para el mismo lugar.

### Las seis piezas del sistema

1. **Actores registrados:** Perfil institucional, roles y presupuesto comprometido con respaldo verificable. Obligatorio para recursos públicos, voluntario para privados.
2. **Rubros y topes:** Quien coordina define rubros y el porcentaje máximo de cada uno, reasignable con registro de cada cambio.
3. **Proveedores validados:** Existencia legal, RUT, beneficiarios finales, experiencia y antecedentes. Quien se inscribe tarde queda con un monto máximo menor.
4. **Asignación con cupo:** Cada asignación descuenta del cupo de su rubro. Cuando se llena, el sistema bloquea.
5. **Factura y recibido:** Factura electrónica verificable ante la DIAN y constancia de quien recibe el bien o servicio.
6. **Cuadre permanente:** Lo facturado no supera lo asignado, ni lo asignado el tope. Cualquier diferencia salta como alerta.

```mermaid
flowchart LR
  P1["1. Actores registrados"]
  P2["2. Rubros y topes"]
  P3["3. Proveedores validados"]
  P4["4. Asignación con cupo"]
  P5["5. Factura y recibido"]
  P6["6. Cuadre permanente"]
  P1 --> P2
  P2 --> P3
  P3 --> P4
  P4 --> P5
  P5 --> P6
```

### Mínimo esperado en el prototipo

- Inscripción y validación de un proveedor.
- Definición de rubros con topes.
- Asignaciones que respetan el cupo dinámico.
- Carga de una factura con su recibido.
- Un tablero que muestre el cuadre por rubro.
- Lo que más pesa: resolver bien el cupo dinámico y las alertas sobre facturas. Los formularios son lo de menos.

### Dónde se registra hoy el gasto

- **SECOP II:** Contratos con recursos públicos, sin identificador común del sismo
- **SIIF Nación:** Sistema financiero del nivel nacional
- **Fondo Milagro:** Patrimonio autónomo bajo derecho privado
- **ONG y cooperantes:** Cada uno en su propio sistema
- **Aportes privados:** Por fuera de los registros del Estado
- **Hojas de cálculo:** Mucha gestión manual

**Meta:** Una plataforma con reglas que se cumplen antes de asignar.

### Sistemas y plataformas

- **No existe una plataforma única:** Conviven SECOP II, los sistemas financieros de cada entidad (SIIF Nación en el nivel nacional), los sistemas de ONG y cooperantes, y mucha hoja de cálculo.
- **Para el prototipo:** Puede ser independiente de todos ellos.

### Datos disponibles

- **Datos abiertos de SECOP I y II:** En datos.gov.co, en CSV y API: contratos, proveedores y compromisos presupuestales por rubro, útiles como referencia de valores y de estructura presupuestal. (https://www.datos.gov.co)
- **Contratos del sismo:** No tienen un identificador común, así que encontrarlos ya es parte del trabajo. Los informes «Transparencia Reconstruye» de Transparencia por Colombia sirven de guía.
- **Datos sintéticos:** Para entidades, presupuestos de la emergencia y facturas, los equipos pueden generar los suyos.

### APIs e integraciones

- API de datos abiertos de SECOP en datos.gov.co.
- Verificación de facturas electrónicas ante la DIAN (por CUFE) y consulta de empresas en el RUES: existen como servicios web de consulta, pero no admiten integración automática libre. En el prototipo deben simularse.
- SECOP II ya valida facturas de proveedores del Estado contra la DIAN, lo que muestra que la integración es viable.

## Innovación (20 %)

> **Qué mira el jurado:** Propone algo nuevo frente a lo que ya existe. Valida antes de asignar, no después. Un tablero muestra lo ya ejecutado; aquí la regla impide gastar por fuera de lo acordado.

### Lo que ya existe y qué falta

La Ley 1523 de 2012 permite contratar bajo derecho privado una vez se declara el desastre, lo que agiliza la respuesta pero flexibiliza los procedimientos. SECOP II debe registrar todo contrato pagado con recursos públicos, pero no cubre las donaciones privadas ni los fondos propios de ONG y cooperantes, y la obligación no siempre se cumple.

Para este sismo, la Contraloría adoptó un plan especial de vigilancia con analítica de datos y alertas tempranas (Resolución 0075 de 2026), y el Fondo Milagro anunció auditorías, herramientas de inteligencia artificial y un tablero público. Son avances, pero ninguno impide una mala asignación: el control preventivo no es vinculante y un tablero muestra lo que ya se ejecutó.

También existen instrumentos de planeación y coordinación: los planes de acción específicos de la Ley 1523 y el esquema de OCHA de quién hace qué y dónde (3W/4W). Ordenan qué se va a hacer, pero no validan proveedores ni impiden gastar por fuera de lo planeado. El reto busca complementarlos, no reemplazarlos.

La solución depende, a futuro, de la UNGRD y las entidades territoriales, el Fondo Milagro (administrado por Fiducoldex), la DIAN, Colombia Compra Eficiente, las cámaras de comercio (RUES), los organismos de control, cooperantes y ONG.

## Viabilidad (15 %)

> **Qué mira el jurado:** La entidad podría adoptarla y sostenerla. Complementa a SECOP y al régimen legal de contratación, simula las verificaciones ante DIAN y RUES que no admiten integración libre, y deja cada cambio de topes registrado y auditable.

### Restricciones

- Tratamiento de datos personales según la Ley 1581 de 2012.
- La plataforma no sustituye a SECOP ni al régimen legal de contratación: los complementa con control previo.
- Todo cambio de topes o asignaciones debe quedar registrado y ser auditable.
- El control no puede frenar compras urgentes: la reasignación de porcentajes debe ser ágil.
- La inscripción de proveedores sigue abierta durante la emergencia, para no dejar por fuera a los de la zona afectada.

### Normas de referencia

- Ley 1523 de 2012 (gestión del riesgo de desastres)
- Ley 1581 de 2012 (datos personales)
- Resolución 0075 de 2026 de la Contraloría

## Pitch (10 %)

> **Qué mira el jurado:** Explica con claridad el problema, la solución y la demo. Muestra el ciclo completo con datos: proveedor validado, rubro con tope, asignación, factura, recibido y la alerta que salta cuando algo no cuadra.

### Qué se entrega

- Un video con el pitch y la demo, idealmente de 1 a 1,5 minutos.
- Una publicación en LinkedIn o X.
- Opcional: repositorio en GitHub y documentos de apoyo.
- La demo debe responder la pregunta del reto: ¿Cómo poner en una misma plataforma el gasto de la emergencia de todos los actores, con reglas que se verifican antes de asignar recursos y no solo después?

