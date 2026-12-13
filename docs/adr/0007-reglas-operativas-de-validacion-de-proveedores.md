# Validación por régimen y evidencia verificable

**Estado:** Aceptado

La validación evalúa a un Proveedor para un gasto concreto bajo el Régimen Contractual Aplicable de esa operación; no es una certificación universal ni aprueba por sí sola la Asignación. Un Bloqueo Duro requiere una causal legal aplicable confirmada en una fuente oficial vigente, con identidad inequívoca y firmeza o ejecutoriedad cuando la norma lo exija, o falsedad documental confirmada; investigaciones, imputaciones, hallazgos de auditoría, coincidencias ambiguas y fallas de fuente no bastan. En contratación directa, la ausencia de RUP no bloquea cuando la norma aplicable lo exime, pero continúa la verificación de las condiciones del proponente.

## Resultados de validación

- `VALIDADO`: no hay restricciones de proveedor pendientes para el gasto evaluado; la Asignación aún debe satisfacer sus controles propios.
- `VALIDADO CON TOPE REDUCIDO`: el Proveedor puede operar dentro del Tope Individual acumulado durante la Emergencia cuando reglas objetivas lo indiquen, como inscripción tardía o trayectoria verificada limitada. Un historial SECOP vacío no demuestra falta de experiencia: se admite evidencia alternativa verificable y solo se aplica el límite por falta de trayectoria cuando esta siga sin acreditarse tras la revisión.
- `PENDIENTE DE REVISIÓN HUMANA`: bloquea nuevas asignaciones mientras se resuelven datos ausentes, vencidos o ambiguos y señales contextuales, como falta de coincidencia RUES, coincidencia PEP/sanción sin alcance confirmado, constitución reciente, incompatibilidad CIIU o posible conflicto. La Revisión Humana del Coordinador termina en una decisión motivada; una consulta fallida no se aprueba sin evidencia oficial verificada manualmente.
- `RECHAZADO`: se aplica solo al confirmarse una inhabilidad legal aplicable o falsedad documental; bloquea nuevas asignaciones al Proveedor durante la Emergencia hasta que el hallazgo se corrija y verifique.

La regla `ACTIVA` de RUES no demuestra por sí sola que la renovación esté al día. Si la vigencia actual es requisito legal para la operación, la falta de evidencia vigente queda pendiente; si no lo es, se registra como alerta y no como bloqueo legal. Un perfil SECOP vacío no demuestra falta de experiencia privada: se admite evidencia alternativa verificable y el Tope Individual reducido se aplica solo cuando un criterio objetivo lo indique, no por ausencia de SECOP por sí sola.

## Controles de operación y excepciones

Los bloqueos de proveedor no se confunden con los controles transaccionales. Un CUFE o documento tributario confirmado como ya aplicado bloquea esa operación; una posible duplicidad o un precio atípico genera una Alerta Preventiva sobre la operación, no el rechazo del Proveedor. Un Tope del Rubro excedido y una violación aritmética o de autenticidad documental siguen siendo Bloqueos Duros. Una Alerta Preventiva solo puede levantarse con justificación auditable o excepción aprobada por un usuario autorizado del Actor que compromete los fondos y el Coordinador, distintos del solicitante; ningún rol puede dispensar un Bloqueo Duro.

Si un impedimento legal se confirma después de crear una Asignación, se detienen nuevas asignaciones y la Autorización de Giro, y el compromiso existente pasa a revisión jurídica documentada. No se cancela automáticamente ni se permite continuar automáticamente. Si la aplicación de un régimen o la consecuencia legal no es clara, no se presume una regla: el caso queda pendiente de revisión.

## Fuentes, privacidad y evolución de reglas

CROMA es una fuente de evidencia, no la autoridad que decide el Estado de Validación. Cada consulta debe conservar la fuente, fecha, resultado y evidencia necesaria; fallas, datos vencidos, falta de coincidencia y respuestas ambiguas nunca se convierten en aprobación. Se minimizan y protegen los datos personales, incluidos los de personas relacionadas; la respuesta externa completa solo se conserva cuando exista justificación u obligación aplicable.

El Coordinador mantiene las reglas de antigüedad, precio y Tope Individual como parámetros explícitos, versionados y auditables; sus cambios son prospectivos y no alteran decisiones pasadas. No se fijan cifras universales sin calibración ni fuente suficiente. Los indicios de sobreprecio y duplicidad probable detienen la operación para revisión, pero no se convierten en una inhabilidad del Proveedor.
