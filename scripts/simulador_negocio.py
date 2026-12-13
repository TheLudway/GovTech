#!/usr/bin/env python3
"""
Simulador de Negocio GovTech Hackathon 2026
Implementa la lógica completa definida en los subagentes para el reto:
"Gasto de la emergencia con control previo"

Sistema que valida proveedores, respeta topes por rubro y cuadra cada peso
con su factura y su recibido antes de que el dinero se gire.
"""

import json
import uuid
import hashlib
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any

# ============================================================
# CONFIGURACIÓN GLOBAL
# ============================================================

BOLSA_TOTAL_INICIAL = 58_290_000_000_000  # $58.29 billones (del reto)
FECHA_DECLARATORIA_EMERGENCIA = datetime(2026, 8, 10)  # Sismo 10 de agosto
DIAS_GRACIA_INSCRIPCION = 30  # días antes de considerarse "tardía"

# Mapeo CIIU-Rubro (simplificado)
MAPA_CIIU_RUBRO = {
    "4100": "construccion",
    "4299": "equipo_medico", 
    "4649": "materiales",
    "8511": "servicios_educacion",
    "8532": "salud_servicios",
    "0150": "agricultura",
}

# Colores para estatus (visualización)
ESTATUS_COLOR = {
    "VALIDADO": "🟢",
    "VALIDADO_CON_TOPE_REDUCIDO": "🟡", 
    "PENDIENTE_HUMANA": "🟠",
    "RECHAZADO": "🔴",
    "SOBRE_TOPE": "🔴",
    "APROBADA": "🟢",
    "BLOQUEADA": "⚫"
}

# ============================================================
# DATA CLASSES (Modelos de Datos)
# ============================================================

@dataclass
class Actor:
    nit: str
    razon_social: str
    tipo: str  # "publico", "privado", "ong", "fondo_milagro"
    presupuesto_comprometido: float = 0.0
    rol: str = "operador"
    activo: bool = True
    fecha_registro: datetime = None
    
    def __post_init__(self):
        if self.fecha_registro is None:
            self.fecha_registro = datetime.now()

@dataclass
class Rubro:
    id: str
    nombre: str
    porcentaje_maximo: float  # ej. 0.20 para 20%
    tope_actual: float = 0.0  # Se calcula de Bolsa Total × porcentaje
    total_asignado: float = 0.0
    historico_reasignaciones: List[Dict] = None
    
    def __post_init__(self):
        if self.historico_reasignaciones is None:
            self.historico_reasignaciones = []

@dataclass  
class Proveedor:
    nit: str
    razon_social: str
    ciuu: str  # Código principal de la empresa
    fecha_inscripcion: datetime
    estado_validacion: str = "PENDIENTE"  # VALIDADO, CON_TOPE_REDUCIDO, PENDIENTE_HUMANA, RECHAZADO
    tope_individual: float = float('inf')  # Monto máximo que puede recibir
    rubro_preferido: str = None
    experiencia_anos: int = 0
    es_tardio: bool = False
    fecha_ultima_actualizacion: datetime = None
    
    def __post_init__(self):
        if self.fecha_ultima_actualizacion is None:
            self.fecha_ultima_actualizacion = datetime.now()

@dataclass
class Asignacion:
    id: str
    actor_nit: str
    proveedor_nit: str
    rubro_id: str
    monto: float
    fecha: datetime = None
    estado: str = "PENDIENTE"  # APROBADA, BLOQUEADA, CANCELADA
    cupo_restante_rubro: float = 0.0
    fecha_aprobacion: datetime = None
    
    def __post_init__(self):
        if self.fecha is None:
            self.fecha = datetime.now()
        if self.fecha_aprobacion is None:
            self.fecha_aprobacion = datetime.now()

@dataclass
class Factura:
    cufe: str  # Código Único de Factura Electrónica
    proveedor_nit: str
    rubro_id: str
    monto: float
    fecha_emision: datetime
    dian_valid: bool = False
    es_duplicado: bool = False
    fecha_registro: datetime = None
    
    def __post_init__(self):
        if self.fecha_registro is None:
            self.fecha_registro = datetime.now()

@dataclass
class Recibido:
    asignacion_id: str
    fecha: datetime
    cantidad: float  # Lo que realmente se entregó
    municipio: str
    observaciones: str = ""
    fecha_registro: datetime = None
    
    def __post_init__(self):
        if self.fecha_registro is None:
            self.fecha_registro = datetime.now()

# ============================================================
# MODO SIMULACIÓN vs. INTEGRACIÓN REAL
# ============================================================

MODO_SIMULACION = True  # Cambiar a False cuando haya APIs reales configuradas

# Configuración de verificación simulada
SIMULAR_DIAN = True
SIMULAR_RUES = True

# ============================================================
# BASE DE DATOS EN MEMORIA
# ============================================================

class BaseDatosSimuladora:
    def __init__(self):
        self.actores: Dict[str, Actor] = {}
        self.rubros: Dict[str, Rubro] = {}
        self.proveedores: Dict[str, Proveedor] = {}
        self.asignaciones: Dict[str, Asignacion] = {}
        self.facturas: Dict[str, Factura] = {}
        self.recibidos: Dict[str, Recibido] = []
        self.bitacora: List[Dict] = []
        
        # Inicializar con datos sintéticos representativos
        self._inicializar_datos_sinteticos()
    
    def _inicializar_datos_sinteticos(self):
        """Configurar datos representativos del escenario de emergencia"""
        
        # 1. Inicializar Bolsa Total
        # Los rubros representarán porcentajes de la bolsa total $58.29 billones
        rubros_iniciales = [
            {"id": "r1", "nombre": "Alojamiento Temporal", "porcentaje": 0.25},  # 25%
            {"id": "r2", "nombre": "Salud y Medicinas", "porcentaje": 0.20},    # 20%
            {"id": "r3", "nombre": "Alimentos y Agua", "porcentaje": 0.20},     # 20%
            {"id": "r4", "nombre": "Infraestructura", "porcentaje": 0.15},      # 15%
            {"id": "r5", "nombre": "Educación", "porcentaje": 0.10},            # 10%
            {"id": "r6", "nombre": "Transporte", "porcentaje": 0.05},           # 5%
            {"id": "r7", "nombre": "Reserva", "porcentaje": 0.05},              # 5% reserva
        ]
        
        for rubro_data in rubros_iniciales:
            rubro = Rubro(
                id=rubro_data["id"],
                nombre=rubro_data["nombre"],
                porcentaje_maximo=rubro_data["porcentaje"]
            )
            # Calcular tope inicial
            rubro.tope_actual = BOLSA_TOTAL_INICIAL * rubro.porcentaje_maximo
            self.rubros[rubro.id] = rubro
        
        # 2. Crear actores representativos
        actores_iniciales = [
            {"nit": "800000001-0", "razon_social": "UNGRD", "tipo": "publico", "rol": "coordinador"},
            {"nit": "800000002-9", "razon_social": "Gobernación de Nariño", "tipo": "publico", "rol": "ejecutor"},
            {"nit": "800000003-7", "razon_social": "Fondo Milagro (Fiducoldex)", "tipo": "fondo_milagro", "rol": "fiduciario"},
            {"nit": "800000004-5", "razon_social": "ONG Apoyo Solidario", "tipo": "ong", "rol": "apoyo"},
        ]
        
        for actor_data in actores_iniciales:
            actor = Actor(**actor_data)
            self.actores[actor.nit] = actor
        
        # 3. Crear proveedores sintéticos (mixto: algunos válidos, algunos atípicos, algunos tardíos)
        hoy = datetime.now()
        
        # Proveedor válido (inscrito con anticipio)
        proveedor1 = Proveedor(
            nit="800100001-2",
            razon_social="Construcciones Beta S.A.S.",
            ciuu="4100",  # Construcción
            fecha_inscripcion=datetime(2026, 7, 20),  # Antes de la emergencia
            estado_validacion="VALIDADO",
            tope_individual=float('inf'),
            rubro_preferido="construccion",
            experiencia_anos=15,
            es_tardio=False
        )
        self.proveedores[proveedor1.nit] = proveedor1
        
        # Proveedor atípico (empresa reciente, CIIU incoherente)
        proveedor2 = Proveedor(
            nit="900100001-0",
            razon_social="Empresa Nueva Ltda.",  # Constitucida hace 2 meses
            ciuu="5210",  # Almacenamiento (no coherente con construcción)
            fecha_inscripcion=hoy - timedelta(days=5),  # Muy tardía
            estado_validacion="PENDIENTE_HUMANA",  # Pendiente revisión
            tope_individual=BOLSA_TOTAL_INICIAL * 0.02,  # Máx 2% por atípico
            rubro_preferido="construccion",
            experiencia_anos=1,  # Muy poca experiencia
            es_tardio=True
        )
        self.proveedores[proveedor2.nit] = proveedor2
        
        # Proveedor tardío (inscrito después de la emergencia)
        proveedor3 = Proveedor(
            nit="800200001-8",
            razon_social="Materiales y Construcciones X",
            ciuu="4100",  # Construcción - coherente
            fecha_inscripcion=datetime(2026, 9, 1),  # 22 días después de la declaratoria
            estado_validacion="VALIDADO_CON_TOPE_REDUCIDO",
            tope_individual=BOLSA_TOTAL_INICIAL * 0.05 * (1 - 22/30),  # Fórmula tardía
            rubro_preferido="construccion",
            experiencia_anos=8,
            es_tardio=True
        )
        self.proveedores[proveedor3.nit] = proveedor3
        
        # Proveedor de ONG (válido)
        proveedor4 = Proveedor(
            nit="800300001-4",
            razon_social="ONG Apoyo Solidario",
            ciuu="8531",  # Servicios sociales
            fecha_inscripcion=datetime(2026, 7, 25),
            estado_validacion="VALIDADO",
            tope_individual=float('inf'),
            rubro_preferido="alimentos",
            experiencia_anos=10,
            es_tardio=False
        )
        self.proveedores[proveedor4.nit] = proveedor4
    
    # Métodos de búsqueda
    def obtener_actor(self, nit: str) -> Optional[Actor]:
        return self.actores.get(nit)
    
    def obtener_rubro(self, rubro_id: str) -> Optional[Rubro]:
        return self.rubros.get(rubro_id)
    
    def obtener_proveedor(self, nit: str) -> Optional[Proveedor]:
        return self.proveedores.get(nit)
    
    def obtener_rubros(self) -> List[Rubro]:
        return list(self.rubros.values())
    
    def obtener_proveedores(self) -> List[Proveedor]:
        return list(self.proveedores.values())
    
    # Operaciones de actores
    def registrar_actor(self, actor: Actor) -> Actor:
        self.actores[actor.nit] = actor
        evento = {
            "tipo": "ACTOR_REGISTRADO",
            "nit": actor.nit,
            "razon_social": actor.razon_social,
            "fecha": datetime.now().isoformat(),
            "usuario": "sistema"
        }
        self._añadir_bitacora(evento)
        return actor
    
    # Operaciones de rubros
    def crear_rubro(self, nombre: str, porcentaje: float, usuario: str = "coordinador") -> Rubro:
        nuevo_id = str(uuid.uuid4())[:8]
        rubro = Rubro(id=nuevo_id, nombre=nombre, porcentaje_maximo=porcentaje)
        rubro.tope_actual = BOLSA_TOTAL_INICIAL * porcentaje
        self.rubros[nuevo_id] = rubro
        
        evento = {
            "tipo": "RUBRO_CREADO",
            "id": nuevo_id,
            "nombre": nombre,
            "porcentaje": porcentaje,
            "tope_inicial": rubro.tope_actual,
            "fecha": datetime.now().isoformat(),
            "usuario": usuario
        }
        self._añadir_bitacora(evento)
        return rubro
    
    def reasignar_porcentaje_rubro(self, rubro_id: str, nuevo_porcentaje: float, usuario: str = "coordinador") -> Dict:
        """Reasigna el porcentaje de un rubro con registro auditable"""
        rubro = self.obtener_rubro(rubro_id)
        if not rubro:
            return {"error": "Rubro no encontrado"}
        
        porcentaje_anterior = rubro.porcentaje_maximo
        rubro.porcentaje_maximo = nuevo_porcentaje
        rubro.tope_actual = BOLSA_TOTAL_INICIAL * nuevo_porcentaje
        
        # Registrar en bitácora
        evento = {
            "tipo": "RUBRO_REASIGNADO",
            "rubro_id": rubro_id,
            "nombre": rubro.nombre,
            "porcentaje_anterior": porcentaje_anterior,
            "porcentaje_nuevo": nuevo_porcentaje,
            "tope_anterior": rubro.tope_actual * (porcentaje_anterior / nuevo_porcentaje) if nuevo_porcentaje > 0 else 0,
            "tope_nuevo": rubro.tope_actual,
            "usuario": usuario,
            "fecha": datetime.now().isoformat()
        }
        self._añadir_bitacora(evento)
        
        # Si el nuevo tope es menor al total asignado, el rubro pasa a SOBRE TOPE
        if rubro.tope_actual < rubro.total_asignado:
            evento_adicional = {
                "tipo": "RUBRO_SOBRE_TOPE",
                "rubro_id": rubro_id,
                "mensaje": f"Nuevo tope (${formato_moneda(rubro.tope_actual)}) es menor al total asignado (${formato_moneda(rubro.total_asignado)}). Se bloquearán nuevas asignaciones hasta reequilibrar.",
                "fecha": datetime.now().isoformat()
            }
            self._añadir_bitacora(evento_adicional)
        
        return {"éxito": True, "rubro": rubro, "evento": evento}
    
    # Operaciones de proveedores
    def inscribir_proveedor(self, proveedor: Proveedor) -> Proveedor:
        """Inscribe un nuevo proveedor y determina su estado de validación"""
        
        # 1. Validar RUT (formato básico)
        if not self._validar_rut_formato(proveedor.ciuu):  # Reutilizando método
            proveedor.estado_validacion = "RECHAZADO"
            proveedor.tope_individual = 0
        # 2. Consultar RUES (simulado)
        elif MODO_SIMULACION:
            proveedor = self._simular_validacion_rues(proveedor)
        else:
            # En modo real, aquí iría llamada API a RUES
            pass
        
        # 3. Guardar
        self.proveedores[proveedor.nit] = proveedor
        
        evento = {
            "tipo": "PROVEEDOR_INSCRITO",
            "nit": proveedor.nit,
            "razon_social": proveedor.razon_social,
            "estado": proveedor.estado_validacion,
            "tope_individual": proveedor.tope_individual,
            "fecha": datetime.now().isoformat(),
            "usuario": "sistema"
        }
        self._añadir_bitacora(evento)
        
        return proveedor
    
    def _simular_validacion_rues(self, proveedor: Proveedor) -> Proveedor:
        """Simula consulta a RUES determina validez"""
        dias_desde_declaratoria = (datetime.now() - FECHA_DECLARATORIA_EMERGENCIA).days
        
        # Lógica simulada basada en características del proveedor
        es_reciente = (datetime.now() - proveedor.fecha_inscripcion).days < 15
        ciiu_coherente = proveedor.ciuu in MAPA_CIIU_RUBRO
        
        # Si es inscripción tardía (>30 días después de declaratoria)
        dias_desde_inscripcion = (datetime.now() - proveedor.fecha_inscripcion).days
        es_tardio = dias_desde_inscripcion > DIAS_GRACIA_INSCRIPCION
        
        # Lógica de decisión
        if es_reciente and not ciiu_coherente:
            # Proveedor reciente + actividad incoherente = atípico
            proveedor.estado_validacion = "PENDIENTE_HUMANA"
            proveedor.tope_individual = BOLSA_TOTAL_INICIAL * 0.02  # 2% máximo
            proveimiento.es_tardio = True
            
        elif es_tardio and ciiu_coherente:
            # Inscripción tardía pero actividad coherente
            factor_tiempo = min(1, dias_desde_inscripcion / DIAS_GRACIA_INSCRIPCION)
            proveedor.estado_validacion = "VALIDADO_CON_TOPE_REDUCIDO"
            proveedor.tope_individual = BOLSA_TOTAL_INICIAL * 0.05 * (1 - factor_tiempo)
            proveedor.es_tardio = True
            
        elif not ciiu_coherente:
            # Actividad incoherente aunque no sea reciente
            proveedor.estado_validacion = "PENDIENTE_HUMANA"
            proveedor.tope_individual = BOLSA_TOTAL_INICIAL * 0.03
            
        else:
            # Proveedor válido
            proveedor.estado_validacion = "VALIDADO"
            proveedor.tope_individual = float('inf')
        
        return proveedor
    
    def _validar_rut_formato(self, ciiu: str) -> bool:
        """Validación básica de formato de RUT (simulada)"""
        # En un sistema real, esto haría validación lógica con dígito verificador
        # Aquí solo verificamos que tenga formato esperado
        return len(ciuu) >= 4 and ciiu.isdigit()
    
    # Operaciones de asignaciones
    def solicitar_asignacion(self, actor_nit: str, proveedor_nit: str, rubro_id: str, monto_solicitado: float, usuario: str = "actor") -> Dict:
        """Solicita una nueva asignación con validación completa"""
        
        resultado = {"estado": "BLOQUEADA", "razones": [], "asignacion": None}
        
        actor = self.obtener_actor(actor_nit)
        proveedor = self.obtener_proveedor(proveedor_nit)
        rubro = self.obtener_rubro(rubro_id)
        
        if not all([actor, proveedor, rubro]):
            resultado["razones"].append("Actor, proveedor o rubro no encontrado")
            return resultado
        
        # 1. Verificar que el actor tenga saldo disponible
        if actor.presupuesto_comprometido <= 0:
            resultado["razones"].append("Actor sin presupuesto comprometido disponible")
            return resultado
        
        # 2. Verificar estado del proveedor
        if proveedor.estado_validacion not in ["VALIDADO", "VALIDADO_CON_TOPE_REDUCIDO"]:
            razon = f"Proveedor con estado: {proveedor.estado_validacion}"
            resultado["razones"].append(razon)
            # Registrar intento de asignación a proveedor no válido
            evento = {
                "tipo": "ASIGNACION_BLOQUEADA_PROVEEDOR_NO_VALIDADO",
                "nit_proveedor": proveedor.nit,
                "estado_proveedor": proveedor.estado_validacion,
                "monto_solicitado": monto_solicitado,
                "razon": razon,
                "fecha": datetime.now().isoformat()
            }
            self._añadir_bitacora(evento)
            return resultado
        
        # 3. Verificar tope individual del proveedor
        if monto_solicitado > proveedor.tope_individual:
            excedente = monto_solicitado - proveedor.tope_individual
            resultado["razones"].append(f"Monto excede tope individual del proveedor en ${formato_moneda(excedente)}")
            # Si es proveedor atípico con tope reducido, bloquear
            if proveedor.estado_validacion == "VALIDADO_CON_TOPE_REDUCIDO":
                evento = {
                    "tipo": "ASIGNACION_BLOQUEADO_TOPE_INDIVIDUAL",
                    "nit_proveedor": proveedor.nit,
                    "monto_solicitado": monto_solicitado,
                    "tope_individual": proveedor.tope_individual,
                    "excedente": excedente,
                    "fecha": datetime.now().isoformat()
                }
                self._añadir_bitacora(evento)
            return resultado
        
        # 4. Verificar cupo disponible en el rubro
        cupo_disponible = rubro.tope_actual - rubro.total_asignado
        if monto_solicitado > cupo_disponible:
            diferencia = monto_solicitado - cupo_disponible
            resultado["razones"].append(f"Cupo insuficiente en rubro. Solicitado: ${formato_moneda(monto_solicitado)}, Disponible: ${formato_moneda(cupo_disponible)}, Diferencia: ${formato_moneda(diferencia)}")
            
            # Verificar si hay posibilidad de reasignación
            if rubro.total_asignado > 0:
                evento = {
                    "tipo": "ASIGNACION_CUPO_INSUFICIENTE",
                    "rubro_id": rubro_id,
                    "nombre_rubro": rubro.nombre,
                    "monto_solicitado": monto_solicitado,
                    "cupo_disponible": cupo_disponible,
                    "diferencia": diferencia,
                    "total_asignado_actual": rubro.total_asignado,
                    "fecha": datetime.now().isoformat()
                }
                self._añadir_bitacora(evento)
            
            # Sugerir reasignación
            sugerencias = self._calcular_reasignacion_posible(rubro_id, monto_solicitado - cupo_disponible)
            if sugerencias:
                resultado["sugerencias_reasignacion"] = sugerencias
            
            return resultado
        
        # 5. Asignación aprobada
        asignacion_id = str(uuid.uuid4())[:8]
        nuevo_cupo_restante = cupo_disponible - monto_solicitado
        
        asignacion = Asignacion(
            id=asignacion_id,
            actor_nit=actor_nit,
            proveedor_nit=proveedor_nit,
            rubro_id=rubro_id,
            monto=monto_solicitado,
            estado="APROBADA"
        )
        
        # Actualizar estados
        rubro.total_asignado += monto_solicitado
        rubro.tope_actual = BOLSA_TOTAL_INICIAL * rubro.porcentaje_maximo  # Recálculo (se mantiene el porcentaje)
        # Nota: tope_actual ya fue calculado al crear; total_asignado aumenta
        
        # Reducir presupuesto del actor
        actor.presupuesto_comprometido -= monto_solicitado
        
        # Guardar
        self.asignaciones[asignacion_id] = asignacion
        
        # Registrar en bitácora
        evento = {
            "tipo": "ASIGNACION_APROBADA",
            "asignacion_id": asignacion_id,
            "actor_nit": actor_nit,
            "proveedor_nit": proveedor_nit,
            "rubro_id": rubro_id,
            "nombre_rubro": rubro.nombre,
            "monto": monto_solicitado,
            "cupo_restante": nuevo_cupo_restante,
            "total_asignado_rubro": rubro.total_asignado,
            "porcentaje_rubro": rubro.porcentaje_maximo * 100,
            "usuario": usuario,
            "fecha": datetime.now().isoformat()
        }
        self._añadir_bitacora(evento)
        
        resultado["estado"] = "APROBADA"
        resultado["asignacion"] = asignacion
        resultado["razones"] = ["Asignación aprobada exitosamente"]
        
        return resultado
    
    def _calcular_reasignacion_posible(self, rubro_id: str, monto_adicional_necesario: float) -> List[Dict]:
        """Calcula sugerencias de reasignación de porcentaje de otros rubros"""
        sugerencias = []
        rubro_destino = self.obtener_rubro(rubro_id)
        
        if not rubro_destino:
            return sugerencias
        
        # Buscar rubros con exceso (total_asignado < tope_actual)
        for rid, rubro in self.rubros.items():
            if rid == rubro_id:
                continue
            
            cupo_disponible = rubro.tope_actual - rubro.total_asignado
            if cupo_disponible > 0:
                # Calcular qué porcentaje mover
                porcentaje_a_mover = min(cupo_disponible, monto_adicional_necesario) / BOLSA_TOTAL_INICIAL * 100
                
                if porcentaje_a_mover > 0.5:  # Mínimo 0.5% para sugerir
                    sugerencias.append({
                        "rubro_origen": rubro.nombre,
                        "rubro_destino": rubro_destino.nombre,
                        "porcentaje_mover": round(porcentaje_a_mover, 2),
                        "cupo_actualmente_disponible": cupo_disponible,
                        "monto_beneficiado": round(porcentaje_a_mover / rubro.porcentaje_maximo * 100, 1) if rubro.porcentaje_maximo > 0 else 0
                    })
        
        return sugerencias
    
    # Operaciones de facturas
    def cargar_factura(self, cufe: str, proveedor_nit: str, rubro_id: str, monto: float, 
                       fecha_emision: datetime, usuario: str = "sistema") -> Factura:
        """Carga una factura y verifica su validez"""
        
        factura = Factura(
            cufe=cufe,
            proveedor_nit=proveedor_nit,
            rubro_id=rubro_id,
            monto=monto,
            fecha_emision=fecha_emision
        )
        
        # Verificar duplicados
        if cufe in [f.cufe for f in self.facturas.values()]:
            factura.es_duplicado = True
            evento = {
                "tipo": "FACTURA_DUPLICADA",
                "cufe": cufe,
                "proveedor_nit": proveedor_nit,
                "monto": monto,
                "fecha": datetime.now().isoformat(),
                "usuario": "sistema"
            }
            self._añadir_bitacora(evento)
        else:
            # Simular validación DIAN
            if SIMULAR_DIAN:
                factura.dian_valid = self._simular_validacion_dian(cufe, proveedor_nit, monto)
            else:
                factura.dian_valid = False  # En modo real, llamada API real
            
            # Verificar coherencia con proveedor y rubro
            proveedor = self.obtener_proveedor(proveedor_nit)
            if proveedor and rubro_id:
                # Verificar que el CIIU del proveedor sea coherente con el rubro
                ciiu_coherente = proveedor.ciuu in MAPA_CIIU_RUBRO.get(rubro_id, [])
                if not ciiu_coherente and not factura.es_duplicado:
                    # Alerta pero no bloquea en la carga - se verifica en cuadre
                    pass
            
            self.facturas[cufe] = factura
        
        return factura
    
    def _simular_validacion_dian(self, cufe: str, nit: str, monto: float) -> bool:
        """Simula validación ante la DIAN por CUFE"""
        # Simulación determinista basada en características
        # En un sistema real, sería llamada API a https://serviciosdian.colombia.gob.co
        
        # Factores que "afectan" la validación:
        valida = True
        
        # Algunas facturas tienen problemas simulados
        if len(cufe) < 15:
            valida = False
        elif cufe.endswith("000"):
            # Facturas terminadas en 000 simuladas como problemas
            valida = False
        
        # 90% de validación exitosa en simulación
        import random
        if random.random() > 0.1:
            valida = True
        else:
            valida = False
        
        return valida
    
    # Operaciones de recibidos
    def cargar_recibido(self, asignacion_id: str, cantidad: float, municipio: str, 
                        observaciones: str = "", usuario: str = "terreno") -> Optional[Recibido]:
        """Carga la constancia de recibido en terreno"""
        
        asignacion = self.obtener_asignacion(asignacion_id)
        if not asignacion or asignacion.estado != "APROBADA":
            return None
        
        recibido = Recibido(
            asignacion_id=asignacion_id,
            fecha=datetime.now(),
            cantidad=cantidad,
            municipio=municipio,
            observaciones=observaciones
        )
        
        self.recibidos.append(recibido)
        
        # Registrar en bitácora
        evento = {
            "tipo": "RECIBIDO_CARGADO",
            "asignacion_id": asignacion_id,
            "nit_proveedor": asignacion.proveedor_nit,
            "rubro_id": asignacion.rubro_id,
            "monto_asignado": asignacion.monto,
            "monto_recibido": cantidad,
            "municipio": municipio,
            "diferencia": asignacion.monto - cantidad,
            "fecha": datetime.now().isoformat(),
            "usuario": usuario
        }
        self._añadir_bitacora(evento)
        
        return recibido
    
    def obtener_asignacion(self, asignacion_id: str) -> Optional[Asignacion]:
        return self.asignaciones.get(asignacion_id)
    
    # Verificación de cuadre permanente
    def verificar_cuadre_permanente(self, asignacion_id: str, factura_cufe: str = None) -> Dict:
        """Verifica las 4 condiciones de cuadre permanente"""
        
        asignacion = self.obtener_asignacion(asignacion_id)
        if not asignacion:
            return {"error": "Asignación no encontrada"}
        
        rubro = self.obtener_rubro(asignacion.rubro_id)
        proveedor = self.obtener_proveedor(asignacion.proveedor_nit)
        
        resultado = {
            "asignacion_id": asignacion_id,
            "cuadre_perfecto": False,
            "condiciones": {},
            "alertas": [],
            "estado_general": "PENDIENTE"
        }
        
        # Condición 1: Lo facturado no supera lo asignado
        # Usamos la factura si se proporciona, si no, revisamos si hay factura asociada
        factura = None
        if factura_cufe:
            factura = self.facturas.get(factura_cufe)
        
        # Si no hay factura específica, usamos el monto de la asignación para la comparación
        monto_factura = factura.monto if factura else 0
        monto_asignado = asignacion.monto
        
        cond1_ok = monto_factura <= monto_asignado
        resultado["condiciones"]["cond1_factura_no_supera_asignacion"] = cond1_ok
        
        if not cond1_ok:
            diferencia = monto_factura - monto_asignado
            resultado["alertas"].append({
                "tipo": "SOBRECosto",
                "descripcion": f"Factura (${formato_moneda(monto_factura)}) excede asignación (${formato_moneda(monto_asignado)}) en ${formato_moneda(diferencia)}",
                "gravedad": "ALTA"
            })
        
        # Condición 2: Lo asignado no supera el tope del rubro
        if rubro:
            cond2_ok = monto_asignado <= rubro.tope_actual - rubro.total_asignado + monto_asignado
            # Simplificado: verificar si el total asignado al rubro + esta asignación no excede el tope
            total_rubro_con_esta = rubro.total_asignado  # Ya incluye la asignación actual
            cond2_ok = monto_asignado <= rubro.tope_actual
            resultado["condiciones"]["cond2_no_supera_tope"] = cond2_ok
            
            if not cond2_ok:
                diferencia = monto_asignado - rubro.tope_actual
                resultado["alertas"].append({
                    "tipo": "SOBRE_TOPE",
                    "descripcion": f"Asignación (${formato_moneda(monto_asignado)}) excede tope del rubro (${formato_moneda(rubro.tope_actual)}) en ${formato_moneda(diferencia)}",
                    "gravedad": "ALTA"
                })
        else:
            cond2_ok = True
        
        # Condición 3: Lo recibido coincide con lo facturado válidamente ante DIAN
        # Revisamos el recibido asociado a esta asignación
        monto_recibido = 0
        recibido_coherente = False
        
        for rec in self.recibidos:
            if rec.asignacion_id == asignacion_id:
                monto_recibido = rec.cantidad
                # Verificar si la factura está validada y el recibido coincide
                if factura and factura.dian_valid:
                    recibo_ok = abs(monto_recibido - monto_factura) < (monto_factura * 0.1)  # Permitir 10% de variación
                    resultado["condiciones"]["cond3_recibido_coincide_factura_dian"] = recibo_ok
                    if recibo_ok:
                        recibido_coherente = True
                    else:
                        diferencia_recibo = abs(monto_recibido - monto_factura)
                        resultado["alertas"].append({
                            "tipo": "FALTA_RECIBIDO",
                            "descripcion": f"Recibido (${formato_moneda(monto_recibido)}) no coincide con factura (${formato_moneda(monto_factura)}) en ${formato_moneda(diferencia_recibo)}",
                            "gravedad": "MEDIA"
                        })
                else:
                    # Si factura no validada DIAN, solo comparar montos
                    resultado["condiciones"]["cond3_recibido_coincide_factura_dian"] = False
                    if monto_recibido > 0:
                        resultado["alertas"].append({
                            "tipo": "FACTURA_NO_VALIDADA_DIAN",
                            "descripcion": "Factura no verificada ante DIAN. Se requiere validación para cuadre completo.",
                            "gravedad": "MEDIA"
                        })
        
        # Si no hay recibido cargado para esta asignación
        if monto_recibido == 0 and not any(r.asignacion_id == asignacion_id for r in self.recibidos):
            resultado["condiciones"]["cond3_recibido_cargado"] = False
            resultado["alertas"].append({
                "tipo": "SIN_RECIBIDO",
                "descripcion": "No se ha cargado constancia de recibido en terreno para esta asignación",
                "gravedad": "MEDIA"
            })
        
        # Condición 4: Lo autorizado no supera lo recibido en terreno
        # Esto es: Giro_Solicitado ≤ Constancia_Recibido.Valor
        # Simplificado: si hay recibido y factura validada, y recibido >= factura, entonces OK
        if monto_recibido > 0 and factura and factura.dian_valid:
            cond4_ok = monto_recibido >= monto_factura
        elif monto_recibido > 0:
            cond4_ok = monto_recibido > 0  # Solo que haya recibido algo
        else:
            cond4_ok = False
        
        resultado["condiciones"]["cond4_autorizado_no_supera_recibido"] = cond4_ok
        
        if not cond4_ok and monto_recibido > 0 and monto_factura > 0:
            diferencia = monto_factura - monto_recibido
            resultado["alertas"].append({
                "tipo": "INCOHERENCIA",
                "descripcion": f"Total autorizado (${formato_moneda(monto_factura)}) supera lo recibido (${formato_moneda(monto_recibido)}) en ${formato_moneda(diferencia)}",
                "gravedad": "ALTA"
            })
        
        # Determinar estado general
        todas_ok = all([
            cond1_ok, cond2_ok, 
            resultado["condiciones"].get("cond3_recibido_coincide_factura_dian", False) or monto_recibido == 0,
            cond4_ok
        ])
        
        # Si no hay alertas, es cuadre perfecto
        if not resultado["alertas"]:
            resultado["cuadre_perfecto"] = True
            resultado["estado_general"] = "CUADRE_PERFECTO"
        elif len([a for a in resultado["alertas"] if a.get("gravedad") == "ALTA"]) > 0:
            resultado["estado_general"] = "ALERTA_ALTA"
        else:
            resultado["estado_general"] = "ALERTA_MEDIA"
        
        return resultado
    
    # Bitácora auditable
    def _añadir_bitacora(self, evento: Dict):
        evento["bitacora_id"] = str(uuid.uuid4())[:8]
        evento["timestamp"] = datetime.now().isoformat()
        self.bitacora.append(evento)
    
    def obtener_bitacora(self, filtros: Dict = None) -> List[Dict]:
        """Obtiene la bitácora con filtros opcionales"""
        if not filtros:
            return self.bitacora
        
        resultado = self.bitacora
        for clave, valor in filtros.items():
            resultado = [e for e in resultado if e.get(clave) == valor]
        return resultado


# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def formato_moneda(monto: float) -> str:
    """Formatea un monto en formato legible colombiano"""
    if monto >= 1e12:
        return f"${monto/1e12:.2f} billones"
    elif monto >= 1e9:
        return f"${monto/1e9:.2f} mil millones"
    elif monto >= 1e6:
        return f"${monto/1e6:.2f} millones"
    elif monto >= 1e3:
        return f"${monto/1e3:.2f} mil"
    else:
        return f"${monto:.2f}"


def ejecutar_flujo_completo_prueba():
    """Ejecuta una prueba completa del flujo P1→P6"""
    
    print("=" * 70)
    print("SIMULADOR GOVTECH HACKATHON 2026 - FLUJO COMPLETO P1→P6")
    print("=" * 70)
    
    db = BaseDatosSimuladora()
    
    print("\n--- P1: ACTORES REGISTRADOS ---")
    print(f"Actores en sistema: {len(db.actores)}")
    for nit, actor in db.actores.items():
        print(f"  {nit}: {actor.razon_social} ({actor.tipo}) - Presupuesto: ${formato_moneda(actor.presupuesto_comprometido)}")
    
    print("\n--- P2: RUBROS Y TOPEs ---")
    print(f"Rubros definidos: {len(db.rubros)}")
    total_tope = 0
    for rubro_id, rubro in db.rubros.items():
        print(f"  {rubro_id}: {rubro.nombre} - Tope: ${formato_moneda(rubro.tope_actual)} ({rubro.porcentaje_maximo*100}% de bolsa)")
        total_tope += rubro.tope_actual
    print(f"  Suma de topes: ${formato_moneda(total_tope)}")
    
    print("\n--- P3: PROVEEDORES VALIDADOS ---")
    print(f"Proveedores en sistema: {len(db.proveedores)}")
    for nit, proveedor in db.proveedores.items():
        color = ESTATUS_COLOR.get(proveedor.estado_validacion, "⚪")
        print(f"  {color} {nit}: {proveedor.razon_social} - Estado: {proveedor.estado_validacion} - Tope individual: ${formato_moneda(proveedor.tope_individual) if proveedor.tope_individual != float('inf') else 'Sin límite'} - CIIU: {proveedor.ciuu}")
    
    print("\n--- P4: ASIGNACIÓN CON CUPO ---")
    
    # Prueba 1: Asignación exitosa
    print("\n>>> Prueba 1: Asignación exitosa a proveedor válido")
    resultado = db.solicitar_asignacion(
        actor_nit="800000001-0",  # UNGRD
        proveedor_nit="800100001-2",  # Construcciones Beta (válido)
        rubro_id="r1",  # Alojamiento Temporal
        monto_solicitado=10_000_000_000  # $10 millones
    )
    print(f"  Estado: {resultado['estado']}")
    if resultado['estado'] == 'APROBADA':
        a = resultado['asignacion']
        print(f"  Asignación ID: {a.id}")
        print(f"  Monto: ${formato_moneda(a.monto)}")
        print(f"  Cupo restante rubro: ${formato_moneda(a.cupo_restante_rubro)}")
    
    # Prueba 2: Asignación a proveedor atípico (debe bloquearse)
    print("\n>>> Prueba 2: Asignación a proveedor atípico (debe bloquearse)")
    resultado2 = db.solicitar_asignacion(
        actor_nit="800000001-0",  # UNGRD
        proveedor_nit="900100001-0",  # Empresa Nueva (atípica)
        rubro_id="r1",  # Alojamiento Temporal
        monto_solicitado=5_000_000_000  # $5 millones
    )
    print(f"  Estado: {resultado2['estado']}")
    for razon in resultado2['razones']:
        print(f"  - {razon}")
    
    # Prueba 3: Asignación que excede cupo del rubro
    print("\n>>> Prueba 3: Asignación que excede cupo del rubro")
    resultado3 = db.solicitar_asignacion(
        actor_nit="800000001-0",  # UNGRD
        proveedor_nit="800100001-2",  # Construcciones Beta (válido)
        rubro_id="r1",  # Alojamiento Temporal
        monto_solicitado=50_000_000_000  # $50 millones (excede tope)
    )
    print(f"  Estado: {resultado3['estado']}")
    for razon in resultado3['razones']:
        print(f"  - {razon}")
    if 'sugerencias_reasignacion' in resultado3 and resultado3['sugerencias_reasignacion']:
        print(f"  Sugerencias de reasignación: {len(resultado3['sugerencias_reasignacion'])}")
        for s in resultado3['sugerencias_reasignacion'][:2]:  # Mostrar máximo 2
            print(f"    - Mover {s['porcentaje_mover']}% de {s['rubro_origen']} a {s['rubro_destino']}")
    
    print("\n--- P5: FACTURA Y RECIBIDO ---")
    
    # Cargar factura
    print("\n>>> Prueba 5.1: Cargar factura verificada")
    fecha_hoy = datetime.now()
    factura1 = db.cargar_factura(
        cufe="CFE12345678901234",
        proveedor_nit="800100001-2",
        rubro_id="r1",
        monto=10_000_000_000,
        fecha_emision=fecha_hoy - timedelta(days=5)
    )
    print(f"  CUFE: {factura1.cufe}")
    print(f"  Monto: ${formato_moneda(factura1.monto)}")
    print(f"  Validada DIAN: {factura1.dian_valid}")
    print(f"  Es duplicado: {factura1.es_duplicado}")
    
    # Prueba 5.2: Cargar recibido
    print("\n>>> Prueba 5.2: Cargar recibido en terreno")
    recibido1 = db.cargar_recibido(
        asignacion_id=resultado['asignacion'].id if 'resultado' in dir() and resultado['estado'] == 'APROBADA' else list(db.asignaciones.keys())[0],
        cantidad=10_000_000_000,
        municipio="Bogotá D.C."
    )
    if recibido1:
        print(f"  Recibido cargado: ${formato_moneda(recibido1.cantidad)} en {recibido1.municipio}")
    
    # Prueba 5.3: Verificar cuadre
    print("\n>>> Prueba 5.3: Verificar cuadre permanente")
    # Usar la primera asignación creada
    first_assignation_id = list(db.asignaciones.keys())[0] if db.asignaciones else None
    if first_assignation_id:
        cuadre = db.verificar_cuadre_permanente(first_assignation_id, factura_cufe=factura1.cufe)
        print(f"  Cuadre perfecto: {cuadre['cuadre_perfecto']}")
        print(f"  Estado general: {cuadre['estado_general']}")
        print(f"  Alertas ({len(cuadre['alertas'])}):")
        for al in cuadre['alertas']:
            print(f"    - [{al['tipo']}] {al['descripcion']}")
    
    print("\n--- P6: BITÁCORA AUDITABLE ---")
    print(f"  Total eventos en bitácora: {len(db.bitacora)}")
    print("  Últimos 5 eventos:")
    for evento in db.bitacora[-5:]:
        tipo = evento.get('tipo', 'desconocido')
        fecha = evento.get('fecha', 'N/A')[:16] if evento.get('fecha') else 'N/A'
        print(f"    [{fecha}] {tipo}")
    
    print("\n" + "=" * 70)
    print("SIMULACIÓN COMPLETADA")
    print("=" * 70)


# ============================================================
# EJECUTAR SI SE CORRE DIRECTAMENTE
# ============================================================

if __name__ == "__main__":
    ejecutar_flujo_completo_prueba()