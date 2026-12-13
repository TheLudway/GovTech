# Gasto de la Emergencia con Control Previo

Plataforma unificada para registrar, validar previamente y cuadrar en tiempo real los recursos públicos y privados destinados a atender una emergencia, impidiendo comprometer o girar dinero por fuera de las reglas acordadas.

## Language

### Gobernanza y Presupuesto

**Emergencia**:
Evento de crisis o desastre declarado oficialmente bajo un Plan de Acción Específico al cual se asocian todos los recursos, reglas de gasto y actores participantes.
_Avoid_: Proyecto, campaña, fondo

**Cierre de Emergencia**:
Estado declarado por el Coordinador que impide nuevos Compromisos Presupuestales y Asignaciones, pero permite completar las operaciones aprobadas que aún tienen Facturas, recibidos o giros pendientes.
_Avoid_: Borrado del expediente, cierre de auditoría

**Coordinador**:
Autoridad responsable de conducir la respuesta a la Emergencia (como la UNGRD o un consejo territorial), facultada exclusivamente para definir los Rubros y reasignar sus porcentajes máximos con registro auditable.
_Avoid_: Administrador, superusuario, dueño

**Actor**:
Organización pública (obligatoria), patrimonio autónomo (como el Fondo Milagro), empresa privada, ONG o cooperante internacional (voluntarios) que compromete y ejecuta recursos propios o administrados dentro de la Emergencia.
_Avoid_: Entidad, cliente, aportante, cuenta

**Régimen Contractual Aplicable**:
Conjunto de normas que rige una operación concreta según el Actor, el origen de los recursos, el objeto y la modalidad de contratación; determina qué verificaciones de Proveedor son legalmente obligatorias. Si no puede establecerse con certeza, la operación requiere Revisión Humana antes de concluir su validación legal.
_Avoid_: Régimen único de la Emergencia, lista universal de requisitos

**Compromiso Presupuestal**:
Respaldo financiero acreditado mediante documento soporte (CDP, certificación fiduciaria o acta/convenio de donación), registrado por un Actor y aprobado por un usuario autorizado distinto de quien lo cargó; solo entonces acredita saldo e incrementa la Bolsa Total. Si está expresado en moneda extranjera, conserva ese monto original y un equivalente verificado en COP con su tasa, fuente y fecha.
_Avoid_: Depósito, recarga, transferencia

**Necesidad Estimada**:
Monto de financiación calculado en el Plan de Acción Específico para atender la Emergencia; es una referencia de planeación, no dinero comprometido ni disponible en la plataforma.
_Avoid_: Bolsa Total, presupuesto disponible

**Bolsa Total**:
Suma viva de todos los Compromisos Presupuestales vigentes, respaldados y verificados que los Actores han registrado en la plataforma para la Emergencia; no equivale a todos los recursos existentes o reportados fuera de ella.
_Avoid_: Necesidad Estimada, presupuesto fijo, caja, saldo bancario

**Aporte Reportado**:
Monto atribuido a un Actor en una fuente externa o declaración que aún no ha sido respaldado y verificado en la plataforma; se informa por separado y no aumenta la Bolsa Total ni habilita gasto.
_Avoid_: Compromiso Presupuestal, saldo disponible

**Rubro**:
Categoría prioritaria de gasto definida por el Coordinador según el Plan de Acción Específico (por ejemplo, Agua y Saneamiento, Alojamiento Temporal o Salud), expresada con un porcentaje máximo de la Bolsa Total.
_Avoid_: Bolsillo, centro de costo, cuenta contable

**Tope del Rubro**:
Monto máximo en pesos que puede asignarse en un Rubro en un instante dado, equivalente al producto entre la Bolsa Total vigente y el porcentaje asignado al Rubro.
_Avoid_: Cupo, presupuesto estático

**Saldo Disponible del Actor**:
Parte de sus Compromisos Presupuestales verificados que aún no está reservada en Asignaciones activas (`compromisos verificados − reservas activas`). Las Facturas y recepciones parciales documentan el uso de una reserva y no se descuentan por segunda vez.
_Avoid_: Bolsa Total, saldo bancario

**Cupo Disponible**:
Margen en pesos que aún puede comprometerse en un Rubro sin exceder su Tope del Rubro (`máx(0, Tope del Rubro − Total Asignado en el Rubro)`).
_Avoid_: Tope, remanente bancario

**Sobre Tope**:
Estado de bloqueo automático en el que entra un Rubro cuando, tras una disminución de la Bolsa Total o una reducción de su porcentaje, su Total Asignado supera su nuevo Tope del Rubro, impidiendo nuevas Asignaciones sin invalidar las ya aprobadas.
_Avoid_: Sobregiro, déficit

### Proveedores y Control Previo

**Proveedor**:
Persona natural o jurídica inscrita para ofrecer bienes o servicios durante la Emergencia, por iniciativa propia o invitación de un Actor; su uso en una Asignación depende de la Validación de Proveedor para ese gasto y de la confirmación de los datos aportados.
_Avoid_: Contratista, vendedor, tercero, beneficiario

**Validación de Proveedor**:
Evaluación documentada que determina si un Proveedor es apto para un gasto específico de la Emergencia, verificando su identidad y existencia legal, RUT, beneficiarios finales, experiencia, antecedentes y pertinencia para los bienes o servicios propuestos. No es una certificación universal ni aprueba por sí sola la Asignación; la evidencia se reutiliza solo mientras siga vigente y se actualiza ante vencimientos o cambios relevantes.
_Avoid_: Certificación universal, aprobación de la compra

**Estado de Validación**:
Resultado de evaluar un Proveedor para un gasto específico: `VALIDADO` (sin restricciones pendientes), `VALIDADO CON TOPE REDUCIDO` (elegible dentro de su Tope Individual), `PENDIENTE DE REVISIÓN HUMANA` (no asignable hasta resolver evidencia o señales inciertas) o `RECHAZADO` (inhabilidad legal aplicable y verificada o falsedad documental confirmada, que bloquea nuevas asignaciones al Proveedor durante la Emergencia hasta corregirse).
Ningún Estado de Validación sustituye los controles propios de la Asignación ni autoriza el giro.
_Avoid_: Semáforo, puntaje de riesgo

**Revisión Humana**:
Evaluación documentada del Coordinador sobre señales contextuales o evidencia que la revisión automática no puede resolver, vinculada al Proveedor y gasto evaluados. Termina en una decisión motivada de aprobación o rechazo; una fuente sin respuesta no se aprueba sin evidencia oficial verificada manualmente.
_Avoid_: Aprobación automática, revisión informal

**Inscripción Tardía**:
Registro de un Proveedor realizado después de declarada la Emergencia (por ejemplo, comercio local de la zona afectada), permitido para no excluir oferta territorial pero sujeto a un Tope Individual reducido.
_Avoid_: Inscripción extemporánea, registro irregular

**Tope Individual**:
Monto acumulado máximo de Asignaciones activas a favor de un Proveedor durante una Emergencia. Se calcula mediante reglas explícitas, auditables y basadas en evidencia objetiva, como la inscripción tardía y la trayectoria verificada.
_Avoid_: Cupo del rubro, capacidad residual

**Proveedor Atípico**:
Proveedor con señales contextuales de riesgo —como constitución reciente, incompatibilidad entre su actividad económica (CIIU) y lo propuesto, o posibles conflictos de interés— que requieren revisión para ese gasto, pero no prueban por sí solas una ilegalidad ni justifican rechazo automático.
_Avoid_: Proveedor ilegal, empresa fantasma

**Bloqueo Duro**:
Regla vinculante de control previo que impide crear una Asignación o emitir una Autorización de Giro ante una violación legal aplicable y verificada, aritmética, de cupo o de autenticidad documental; no admite excepciones.
_Avoid_: Advertencia, alerta informativa

**Alerta Preventiva**:
Freno de control previo, limitado a una operación, ante anomalías contextuales (como posible sobrecosto, posible duplicidad de factura o duplicidad territorial) que la detiene hasta registrar una justificación auditable o una excepción aprobada por el Actor autorizado y el Coordinador. No convierte por sí sola al Proveedor en rechazado.
_Avoid_: Error fatal, notificación pasiva

**Duplicidad Confirmada de Factura**:
Reutilización confirmada del mismo CUFE o documento tributario ya aplicado a otra operación, que bloquea la nueva operación sin implicar por sí sola el rechazo del Proveedor.
_Avoid_: Posible duplicidad, similitud de factura

**Posible Duplicidad Territorial**:
Coincidencia entre Asignaciones activas de distintos Actores para una necesidad equivalente en el mismo municipio y en periodos de entrega que se solapan; genera una Alerta Preventiva, no un rechazo automático.
_Avoid_: Duplicidad confirmada, gasto fraudulento

### Ejecución, Soportes y Cuadre

**Asignación**:
Reserva vinculante y aprobada previamente de recursos de un Actor hacia un Proveedor validado para entregar bienes o servicios específicos en un Rubro y municipio determinados, que descuenta de inmediato del saldo del Actor y del Cupo Disponible del Rubro.
_Avoid_: Contrato, orden de pago, desembolso

**Estado de Asignación**:
Situación de una Asignación en su ciclo de vida, desde borrador y aprobación, pasando por ejecución y recepción, hasta Autorización de Giro, confirmación externa del giro o cancelación.
_Avoid_: Estado de pago bancario

**Cancelación de Asignación**:
Cierre auditable de una Asignación que no continuará, liberando solo el monto aún no facturado ni recibido y conservando todos sus documentos y eventos anteriores.
_Avoid_: Borrado, reversión histórica

**Verificación Externa**:
Consulta registrada a una fuente externa —como una integración de CROMA o una fuente oficial— para confirmar un dato, conservando método, fuente, fecha y resultado. Si la fuente falla, el dato queda pendiente hasta una consulta exitosa o una verificación manual documentada con evidencia oficial; nunca se reemplaza por una simulación ni se considera aprobado por defecto.
_Avoid_: Dato estimado, simulación no identificada

**Documento Protegido**:
Documento de Soporte original que contiene datos personales, financieros o información no destinada a publicación general; el Proveedor accede a sus propios documentos, el Actor a los de sus operaciones, el Coordinador a los expedientes de la Emergencia y los auditores autorizados según su alcance; cada acceso queda registrado.
_Avoid_: Documento público íntegro

**Documento de Soporte**:
Archivo que respalda un dato u operación del proceso, como el Compromiso Presupuestal, la identidad y habilitación del Proveedor, la Factura o la Constancia de Recibido; puede entregarse en PDF o en una hoja de cálculo, sin que el formato por sí solo pruebe su validez oficial.
_Avoid_: Evidencia informal, dato digitado

**Factura**:
Factura electrónica de venta identificada por su CUFE y validable ante la DIAN, o documento soporte electrónico aplicable a adquisiciones de sujetos no obligados a facturar; acredita el cobro de bienes o servicios entregados. Un PDF o una hoja de cálculo pueden acompañarla, pero no reemplazan el documento tributario exigible.
_Avoid_: Cuenta de cobro informal, recibo, cotización

**Constancia de Recibido**:
Acta o soporte aprobado por el responsable en terreno que certifica qué bienes, obras o servicios llegaron efectivamente, en qué cantidades, fecha, estado y municipio; puede presentarse como PDF o planilla de recepción, pero una hoja editable por sí sola no acredita la aprobación.
_Avoid_: Guía de despacho, promesa de entrega

**Entrega Parcial**:
Entrega de una parte de los bienes o servicios de una Asignación, respaldada por la Factura y la Constancia de Recibido correspondientes a esa parte.
_Avoid_: Entrega incompleta no conciliada

**Cuadre Permanente**:
Verificación continua de que, para cada operación y Rubro, lo autorizado no supera lo recibido en terreno, lo recibido coincide con lo facturado válidamente ante la DIAN, lo facturado no supera lo asignado y lo asignado respeta el Tope del Rubro.
_Avoid_: Conciliación mensual, auditoría posterior

**Autorización de Giro**:
Estado final que habilita al Actor o fiduciaria a desembolsar recursos únicamente cuando la Factura verificada y la Constancia de Recibido cumplen el Cuadre Permanente frente a su Asignación.
_Avoid_: Pago bancario, transferencia ejecutada

**Bitácora Auditable**:
Registro cronológico de solo anexado que conserva cada Compromiso Presupuestal, cambio de porcentaje de Rubro, validación de Proveedor, Asignación, excepción a una Alerta Preventiva, Factura, Constancia de Recibido, corrección y huella de sus documentos soporte, de modo que las alteraciones posteriores sean detectables.
_Avoid_: Historial editable, log técnico

**Corrección Auditable**:
Evento nuevo que corrige el efecto de un registro confirmado, identifica el registro original y consigna el motivo y responsable, sin borrar ni sobrescribir el historial anterior.
_Avoid_: Edición retroactiva, eliminación del registro

**Vista Pública**:
Consulta de solo lectura y sin inicio de sesión que muestra cifras, actores, proveedores jurídicos, Rubros, municipios, estados y decisiones de la Emergencia sin revelar documentos íntegros ni datos personales protegidos.
_Avoid_: Panel administrativo, expediente abierto
