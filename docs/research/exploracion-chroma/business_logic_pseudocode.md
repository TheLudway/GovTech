# Lógica de Negocio: Pseudocódigo del Sistema de Control Previo

## Visión General

Este documento describe la lógica central del sistema GovTech Hackathon 2026,
enfocándose en los puntos críticos identificados en la arquitectura anterior.

---

## 1. Validación de Proveedores

### 1.1 Inscripción Inicial

```
FUNCTION inscribir_proveedor(datos_proveedor):
    resultados = []
    
    // 1. Validar RUT/RUES (simulado)
    rut_validado = validar_rut_simulado(datos_proveedor.nit)
    if not rut_validado:
        return {estado: "PENDIENTE_DE_REVISIÓN_HUMANA", errores: ["RUT inválido"]}
    
    // 2. Consultar actividad CIIU
    ciiu = consultar_ciiu_rues(datos_proveedor.nit)
    datos_proveedor.cIIU = ciiu
    
    // 3. Verificar fecha de inscripción vs duración de emergencia
    dias_desde_inscripcion = FECHA_ACTUAL - datos_proveedor.fecha_inscripcion
    es_tardia = dias_desde_inscripcion > DIAS_GRACIA_INSCRIPCION (30 días)
    
    // 4. Determinar estado y tope individual
    IF es_tardia:
        datos_proveedor.estado = "VALIDADO_CON_TOPE_REDUCIDO"
        datos_proveedor.tope_individual = CALCULAR_TOPE_REDUCIDO(
            datos_proveedor.monto_solicitado,
            factor_tardia = 0.7  // 30% menos por inscribirse tarde
        )
    ELSE:
        datos_proveedor.estado = "VALIDADO"
        datos_proveedor.tope_individual = datos_proveedor.monto_solicitado
    
    // 5. Verificar actividad vs rubro solicitado
    compatibilidad = validar_compatibilidad_ciiu_rubro(ciiu, datos_proveedor.rubro_solicitado)
    IF not compatibilidad:
        datos_proveedor.estado = "ACTIVIDAD_ATÍPICA"
        // Se permite pero con monto máximo 50% y alerta
        datos_proveedor.tope_individual = datos_proveedor.tope_individual * 0.5
    
    resultados.push(datos_proveedor)
    return resultados
```

### 1.2 Validación de Compatibilidad CIIU-Rubro

```
FUNCTION validar_compatibilidad_ciiu_rubro(ciiu_solicitado, rubro_solicitado):
    // Mapeo de CIIU a rubros emergencia
    mapa_compatibilidad = {
        "4100": ["construcción", "infraestructura"],
        "4299": ["equipo_medico", "tecnología"],
        "4649": ["materiales", "alimentos"],
        "8511": ["servicios_educacion", "capacitacion"],
        "8532": ["salud_servicios"],
        "0150": ["agricultura", "genero_alimentos"]
    }
    
    FOR ciiu, rubros_posibles IN mapa_compatibilidad:
        IF ciiu_solicitado IN rubros_posibles:
            IF rubro_solicitado IN rubros_posibles:
                return TRUE
    
    // Verificar rubro wildcard o "otros"
    IF rubro_solicitado == "OTROS" OR rubro_solicitado == "VARIOS":
        return TRUE
    
    return FALSE
```

---

## 2. Sistema de Rubros y Topes Dinámicos

### 2.1 Definición Inicial

```
FUNCTION definir_rubros(bolsa_total, lista_rubros):
    // lista_rubros = [{nombre, porcentaje_sugerido}, ...]
    rubros = []
    presupuesto_asignado = 0
    
    FOR cada_rubro EN lista_rubros:
        tope_rubro = bolsa_total * cada_rubro.porcentaje_sugerido
        rubro = {
            id: generar_id(),
            nombre: cada_rubro.nombre,
            porcentaje_maximo: cada_rubro.porcentaje_sugerido,
            tope_actual: tope_rubro,
            total_asignado: 0,
            historico_reasignaciones: []
        }
        rubros.push(rubro)
        presupuesto_asignado += tope_rubro
    
    // Ajuste si la suma excede el 100%
    IF presupuesto_asignado > bolsa_total:
        // Reducir proporcionalmente
        factor = bolsa_total / presupuesto_asignado
        FOR cada_rubro EN rubros:
            cada_rubro.porcentaje_maximo *= factor
            cada_rubro.tope_actual *= factor
    
    RETURN rubros
```

### 2.2 Asignación con Cupo Dinámico

```
FUNCTION solicitar_asignacion(proveedor_nit, rubro_id, monto_solicitado):
    resultados = {}
    
    // 1. Obtener datos del proveedor y rubro
    proveedor = OBTENER_PROVEEDOR(proveedor_nit)
    rubro = OBTENER_RUBRO(rubro_id)
    
    // 2. Verificar estado del proveedor
    IF proveedor.estado != "VALIDADO":
        return {estado: "BLOQUEADO", razon: "Proveedor no validado"}
    
    // 3. Verificar tope individual del proveedor
    IF monto_solicitado > proveedor.tope_individual:
        return {estado: "BLOQUEADO", razon: f"Monto excede tope individual ({proveedor.tope_individual})"}
    
    // 4. Verificar cupo disponible en rubro
    cupo_disponible = rubro.tope_actual - rubro.total_asignado
    
    IF monto_solicitado > cupo_disponible:
        // Opción: reasignación de topes
        return {estado: "CUPO_INSUFICIENTE", 
                cupo_disponible: cupo_disponible,
                monto_solicitado: monto_solicitado,
                reasignacion_sugerida: CALCULAR_REASIGNACION(rubro)}
    
    // 5. Aprobar asignación
    rubro.total_asignado += monto_solicitado
    rubro.tope_actual -= monto_solicitado  // Reducir tope restante
    
    // 6. Registrar en bitácora
    BITACORA_AGREGAR({
        tipo: "ASIGNACION",
        proveedor_nit: proveedor_nit,
        rubro_id: rubro_id,
        monto: monto_solicitado,
        cupo_restante: rubro.tope_actual,
        timestamp: FECHA_HORAActual()
    })
    
    return {
        estado: "APROBADA",
        asignacion_id: generar_id(),
        cupo_restante: rubro.tope_actual,
        porcentaje_uso: (rubro.total_asignado / rubro.tope_original) * 100
    }
```

### 2.3 Cálculo de Reasignación

```
FUNCTION CALCULAR_REASIGNACION(rubro_con_cupo_insuficiente):
    // Sugerir reasignación de porcentaje de otros rubros
    // Prioridad: rubros con exceso > rubros con cupo disponible
    
    rubros_con_exceso = OBTENER_RUBROS_CON_EXCESO()
    rubros_con_cupo = OBTENER_RUBROS_CON_CUPO_DISPONIBLE()
    
    sugerencias = []
    
    FOR cada_rubro_con_exceso EN rubros_con_exceso:
        porcentaje_a_mover = MIN(
            cada_rubo_con_exceso.tope_actual - cada_rubro_con_exceso.total_asignado,
            monto_adicional_necesario
        )
        
        IF porcentaje_a_mover > 0:
            sugerencias.push({
                rubro_origen: cada_rubro_con_exceso.nombre,
                rubro_destino: rubro_con_cupo_insuficiente.nombre,
                porcentaje: porcentaje_a_mover
            })
    
    RETURN sugerencias
```

---

## 3. Verificación de Facturas y Recibidos

### 3.1 Validación DIAN por CUFE

```
FUNCTION validar_factura_dian(cufe):
    respuesta = CALL_API_DIAN(f"/validar?cufe={cufe}")
    
    IF respuesta.status == "VALID":
        factura = {
            cufe: cufe,
            proveedor_nit: respuesta.nit,
            monto: respuesta.monto,
            fecha: respuesta.fecha,
            dian_valid: TRUE,
            vigente: respuesta.vigente
        }
        RETURN factura
    ELSE:
        factura = {
            cufe: cufe,
            proveedor_nit: respuesta.nit,
            monto: respuesta.monto,
            fecha: respuesta.fecha,
            dian_valid: FALSE,
            motivo_fallo: respuesta.motivo  // e.g., "VENCIDA", "NO_COINCIDE_NIT"
        }
        RETURN factura
```

### 3.2 Cuadre Permanente

```
FUNCTION verificar_cuadre(asignacion_id, factura_cufe, recibido_data):
    asignacion = OBTENER_ASIGNACION(asignacion_id)
    factura = validar_factura_dian(factura_cufe)
    
    resultados = {
        asignacion_id: asignacion_id,
        factura_verificada: factura.dian_valid,
        cuadre_factura_asignacion: NULL,
        cuadre_asignacion_tope: NULL,
        alertas: []
    }
    
    // 1. Verificar: Factura ≤ Asignación
    IF factura.monto <= asignacion.monto:
        resultados.cuadre_factura_asignacion = "OK"
    ELSE:
        diferencia = factura.monto - asignacion.monto
        resultados.alertas.push({
            tipo: "SOBRECosto",
            descripcion: f"Factura ${formatear_monto(factura.monto)} excede asignación ${formatear_monto(asignacion.monto)} en ${formatear_monto(diferencia)}",
            gravedad: "ALTA"
        })
        resultados.cuadre_factura_asignacion = "SOBRECosto"
    
    // 2. Verificar: Asignación ≤ Tope del Rubro
    rubro = OBTENER_RUBRO(asignacion.rubro_id)
    IF asignacion.monto <= rubro.tope_actual:
        resultados.cuadre_asignacion_tope = "OK"
    ELSE:
        diferencia = asignacion.monto - rubro.tope_actual
        resultados.alertas.push({
            tipo: "SOBRE_TOPE",
            descripcion: f"Asignación ${formatear_monto(asignacion.monto)} excede tope rubro ${rubro.nombre} en ${formatear_monto(diferencia)}",
            gravedad: "ALTA"
        })
        resultados.cuadre_asignacion_tope = "SOBRE_TOPE"
    
    // 3. Verificar: Recibido ≥ Factura (o entrega documentada)
    IF recibido_data:
        IF recibido_data.cantidad >= factura.monto:
            resultados.cuadre_recibido_factura = "OK"
        ELSE:
            diferencia = factura.monto - recibido_data.cantidad
            resultados.alertas.push({
                tipo: "FALTA_ENTREGA",
                descripcion: f"Por cubrir ${formatear_monto(diferencia)} entre factura y recibido",
                gravedad: "MEDIA"
            })
            resultados.cuadre_recibido_factura = "PARCIAL"
    ELSE:
        resultados.cuadre_recibido_factura = "SIN_DATOS"
        resultados.alertas.push({
            tipo: "SIN_RECIBIDO",
            descripcion: "No se ha cargado constancia de recibido",
            gravedad: "MEDIA"
        })
    
    // 4. Determinar estado general
    IF resultados.alertas_vacío:
        resultados.estado_general = "CUADRE_PERFECTO"
    ELSE IF hay_alertas_alta:
        resultados.estado_general = "ALERTA_PREVENTIVA"
    ELSE:
        resultados.estado_general = "ALERTA_MEDIA"
    
    RETURN resultados
```

---

## 4. Flujo Completo P1 → P6 (Pseudocódigo)

```
FUNCTION procesar_ciclo_completo(solicitud):
    // P1: Actor registrado (verificar que existe y tiene presupuesto)
    IF not OBTENER_ACTOR(solicitud.actor_nit).activo:
        return ERROR "Actor inactivo"
    
    // P2: Rubro con tope verificado
    rubro = OBTENER_RUBRO(solicitud.rubro_id)
    IF not rubro:
        return ERROR "Rubro no definido"
    
    // P3: Proveedor validado
    proveedor = OBTENER_PROVEEDOR(solicitud.proveedor_nit)
    IF proveedor.estado != "VALIDADO":
        return ERROR "Proveedor no validado"
    
    // P4: Asignación con cupo dinámico
    asignacion = SOLICITAR_ASIGNACION(
        proveedor_nit: solicitud.proveedor_nit,
        rubro_id: solicitud.rubro_id,
        monto_solicitado: solicitud.monto
    )
    
    IF asignacion.estado == "BLOQUEADO":
        // Intentar reasignación de topes
        sugerencias = CALCULAR_REASIGNACION(rubro)
        return {estado: "BLOQUEADO", reasignacion_sugerida: sugerencias}
    
    IF asignacion.estado == "CUPO_INSUFICIENTE":
        return {estado: "CUPO_INSUFICIENTE", ...}
    
    // P5: Cargar factura y recibido
    factura = CARGAR_FACTURA(solicitud.cufe)
    validacion_dian = validar_factura_dian(factura.cufe)
    
    recibido = CARGAR_RECIBIDO(solicitud.datos_recibido)
    
    // P6: Verificación de cuadre permanente
    cuadre = VERIFICAR_CUADRE(
        asignacion_id: asignacion.asignacion_id,
        factura_cufe: factura.cufe,
        recibido_data: recibido
    )
    
    RETURN {
        paso: "P1→P6 completado",
        asignacion: asignacion,
        factura: factura,
        validacion_dian: validacion_dian,
        recibido: recibido,
        cuadre: cuadre,
        lista_alertas: cuadre.alertas,
        estado_general: cuadre.estado_general
    }
```

---

## 5. Casos Fronterizo y Manejo de Errores

### 5.1 Reasignación de Topes (Regla de Negocio)

```
REGLA: Un rubro solo puede ser reasignado si:
1. El cambio es solicitado por el Coordinador de Emergencia
2. El cambio está debidamente registrado en la bitácora con justificación
3. El nuevo tope no deja ningún rubro por debajo del 5% de la bolsa total
4. Cada cambio de tope modifica el histórico y notifica a todas las partes interesadas
```

### 5.2 Proveedor Inscrito Tardíamente

```
REGLA: Quien se inscribe después de los primeros 30 días de declarada la emergencia:
- Tiene un tope individual reducido al 70% del monto solicitado
- Su actividad debe ser validada manualmente por el equipo de control
- No puede participar en licitaciones directas sin autorización especial
- Sus asignaciones contribuyen al tope del rubro (no hay tope individual aparte)
```

### 5.3 Factura Duplicada

```
DETECCIÓN: El sistema mantiene un índice hash de CUFE.
SI un nuevo CUFE coincide con uno ya procesado:
- Bloquear asignación automáticamente
- Generar alerta: "POSIBLE FACTURA DUPLICADA"
- Solicitar verificación manual al equipo de control
- Guardar en bitácora: tipo="POSIBLE_DUPLICADA", cufe_hash=hash, frecuencia=repetido_x_veces
```

---

## 6. Indicadores Calculados en Tiempo Real

```
INDICADOR 1: Porcentaje de gasto por rubro
 Fórmula: (total_asignado[rubro] / tope_original[rubro]) * 100
 Umbral de alerta: > 90% → warning, > 95% → bloqueo nuevo asignaciones

INDICADOR 2: Tiempo de ejecución por rubro
 Fórmula: (fecha_hoy - fecha_primer_asignacion[rubro]) días
 Meta: Inmediato con cada registro (vs. hoy: indeterminado, 3+ meses)

INDICADOR 3: Porcentaje del gasto asociado a proveedor validado
 Fórmula: (total_asignado_a_proveedores_validados / total_asignado_todo) * 100
 Meta: 100% (hoy: no se mide, contratos sin identificador común en SECOP)

INDICADOR 4: Detección de proveedores atípicos
 Fórmula: Contar proveedores con:
   - Fecha de constitución < 1 año vs. emergencia
   - Actividad CIIU incompatible con rubro (sin compatibilidad)
   - Inscripción en emergencia > 60 días después de declarada
 Meta: 0 proveedores atípicos no detectados
```

---

## 7. Resumen de Fórmulas Clave

| Fórmula | Descripción |
|---------|-------------|
| `Tope_Rubro = Bolsa_Total × Porcentaje_Máximo` | Definición inicial |
| `Cupo_Disponible = Tope_Actual - Total_Asignado` | Para cada asignación |
| `Tope_Individual = Monto_Solicitado × Factor_Tardia/Normal` | Según fecha inscripción |
| `Cuadre_OK = (Factura ≤ Asignación) AND (Asignación ≤ Tope)` | Lógica central |
| `Alertas = SOBRE_COSTO OR SOBRE_TOPE OR FALTA_RECIBIDO O DUPLICADA` | Detector de anomalías |
| `Porcentaje_Uso = (Total_Asignado / Tope_Original) × 100` | Indicador de saturación |