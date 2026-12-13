#!/usr/bin/env python3
"""
Agente Validador del GovTech Hackathon 2026
Valida la solución completa usando el simulador de negocio y Chroma DB
"""

import json
import sys
import os
from datetime import datetime

sys.path.insert(0, '/home/nicolis15/govtech-repo')
from scripts.simulador_negocio import BaseDatosSimuladora, formato_moneda, BOLSA_TOTAL_INICIAL
from scripts.conectar_chroma import buscar_semantico, cargar_datos_chroma

# ============================================================
# CONFIGURACIÓN DE VALIDACIÓN
# ============================================================

CRITERIOS_EVALUACION = {
    "Impacto público": {
        "peso": 30,
        "indicadores": [
            "Sobrencosto detectado antes del giro",
            "Proveedor atípico bloqueado",
            "Factura duplicada evitada",
            "Cuadre por rubro visto al instante"
        ]
    },
    "Solución técnica": {
        "peso": 25,
        "indicadores": [
            "Cupo dinámico recalculado",
            "Tope por rubro respetado",
            "Porcentaje cambia con cada compromiso",
            "Rubro que queda por encima de su tope"
        ]
    },
    "Innovación": {
        "peso": 20,
        "indicadores": [
            "Valida antes de asignar, no después",
            "Tablero muestra lo ejecutado",
            "Regla impide gastar por fuera de lo acordado",
            "Integración RUES + DIAN + SECOP"
        ]
    },
    "Viabilidad": {
        "peso": 15,
        "indicadores": [
            "Complementa a SECOP",
            "Verificaciones DIAN y RUES simuladas",
            "Cambios de topes registrados y auditable",
            "Control no frena compras urgentes"
        ]
    },
    "Pitch": {
        "peso": 10,
        "indicadores": [
            "Muestra el ciclo completo con datos",
            "Proveedor validado, rubro con tope",
            "Asignación, factura, recibido",
            "Alerta que salta cuando algo no cuadra"
        ]
    }
}

# ============================================================
# EJECUTOR DE VALIDACIÓN
# ============================================================

class AgenteValidacion:
    """Agente que valida la solución completa"""
    
    def __init__(self):
        self.puntuacion_total = 0
        self.puntuacion_por_criterio = {}
        self.resultados = []
        
    def validar_simulador(self):
        """Valida usando el simulador de negocio"""
        print("=" * 70)
        print("AGENTE VALIDADOR: Simulador de Negocio")
        print("=" * 70)
        
        db = BaseDatosSimuladora()
        
        # Configurar presupuesto
        db.actores['800000001-0'].presupuesto_comprometido = BOLSA_TOTAL_INICIAL * 0.01
        db.actores['800000002-9'].presupuesto_comprometido = BOLSA_TOTAL_INICIAL * 0.005
        db.actores['800000003-7'].presupuesto_comprometido = BOLSA_TOTAL_INICIAL * 0.003
        db.actores['800000004-5'].presupuesto_comprometido = BOLSA_TOTAL_INICIAL * 0.002
        
        resultados = []
        
        # Prueba 1: Asignación a proveedor válido
        print("\n[P1] Asignación a proveedor VALIDADO...")
        r = db.solicitar_asignacion(
            actor_nit='800000001-0',
            proveedor_nit='800100001-2',
            rubro_id='r1',
            monto_solicitado=10_000_000_000
        )
        estado = "✓ APROBADA" if r['estado'] == 'APROBADA' else "✗ BLOQUEADA"
        print(f"   Resultado: {estado}")
        print(f"   Justificación: {'Proveedor validado, cupo disponible' if r['estado'] == 'APROBADA' else 'Proveedor no validado o cupo insuficiente'}")
        self.resultados.append(f"P1 - Proveedor validado: {r['estado']}")
        
        # Prueba 2: Asignación a proveedor atípico
        print("\n[P2] Asignación a proveedor ATÍPICO (debe bloquearse)...")
        r2 = db.solicitar_asignacion(
            actor_nit='800000001-0',
            proveedor_nit='900100001-0',
            rubro_id='r1',
            monto_solicitado=5_000_000_000
        )
        estado2 = "✓ BLOQUEADA" if r2['estado'] == 'BLOQUEADA' else "✗ APROBADA (ERROR)"
        print(f"   Resultado: {estado2}")
        print(f"   Justificación: {'Sistema bloqueó proveedor atípico' if r2['estado'] == 'BLOQUEADA' else 'ERROR: Dejó asignar a proveedor atípico'}")
        self.resultados.append(f"P2 - Proveedor atípico bloqueado: {r2['estado']}")
        
        # Prueba 3: Cuadre permanente
        print("\n[P3] Verificación de Cuadre Permanente...")
        first_id = list(db.asignaciones.keys())[0] if db.asignaciones else None
        if first_id:
            cuadre = db.verificar_cuadre_permanente(first_id)
            cuadre_ok = cuadre['cuadre_perfecto']
            print(f"   Resultado: {'✓ CUADRE PERFECTO' if cuadre_ok else '✗ ALERTAS'}")
            print(f"   Justificación: {'Todas las 4 condiciones cumplidas' if cuadre_ok else 'Algunas condiciones no cumplidas'}")
            self.resultados.append(f"P3 - Cuadre perfecto: {'Sí' if cuadre_ok else 'No'}")
        
        return len(self.resultados)
    
    def validar_chroma(self):
        """Valida usando búsquedas en Chroma DB"""
        print("\n" + "=" * 70)
        print("AGENTE VALIDADOR: Búsquedas Semánticas Chroma DB")
        print("=" * 70)
        
        datos = cargar_datos_chroma()
        self.puntuacion_total = 0
        
        # Validar cada criterio
        for criterio, config in CRITERIOS_EVALUACION.items():
            print(f"\nValidando criterio: {criterio} (peso {config['peso']}%)")
            print(f"   Indicadores: {', '.join(config['indicadores'][:2])}...")
            
            # Buscar en chunks
            encontrados = 0
            for indicador in config['indicadores']:
                resultado = buscar_semantico(indicador, limit=1)
                if len(resultado) > 0:
                    encontrados += 1
                    print(f"   ✓ '{indicador[:30]}...' encontrado en Chroma")
                else:
                    print(f"   ✗ '{indicador[:30]}...' no encontrado")
            
            # Calcular puntuación parcial (máx 100 por criterio)
            porcentaje_encontrados = (encontrados / len(config['indicadores'])) * 100
            puntuacion_criterio = min(porcentaje_encontrados, 100)
            self.puntuacion_por_criterio[criterio] = puntuacion_criterio
            self.puntuacion_total += puntuacion_criterio * config['peso'] / 100
            
            print(f"   Puntuación parcial: {puntuacion_criterio:.1f}/100")
        
        print(f"\nPuntuación total agenetada: {self.puntuacion_total:.1f}/100")
        return self.puntuacion_total
    
    def generar_informe(self):
        """Genera un informe detallado de validación"""
        print("\n" + "=" * 70)
        print("INFORME DE VALIDACIÓN DEL SISTEMA GOVTECH HACKATHON 2026")
        print("=" * 70)
        
        print(f"\n📊 Puntuación Final: {self.puntuacion_total:.1f}/100")
        print(f"\nPuntuación por Criterio:")
        for criterio, puntuacion in self.puntuacion_por_criterio.items():
            peso = CRITERIOS_EVALUACION[criterio]['peso']
            print(f"  {criterio}: {puntuacion:.1f}/100 (peso real: {peso}%)")
        
        print(f"\n📋 Hallazgos Principales:")
        for r in self.resultados[-6:]:  # Últimos 6 resultados
            print(f"  - {r}")
        
        print(f"\n🔍 Cobertura de Indicadores Chroma:")
        # Contar cuántos indicadores se encontraron
        total_indicadores = sum(len(c['indicadores']) for c in CRITERIOS_EVALUACION.values())
        total_encontrados = sum(
            sum(1 for i in c['indicadores'] if any(b['id'] for b in buscar_semantico(i, limit=1)))
            for c in CRITERIOS_EVALUACION.values()
        )
        porcentaje_cobertura = (total_encontrados / total_indicadores) * 100 if total_indicadores > 0 else 0
        print(f"  {total_encontrados}/{total_indicadores} indicadores cubiertos ({porcentaje_cobertura:.1f}%)")
        
        print(f"\n✅ Sistema {'APTO para presentación' if self.puntuacion_total >= 60 else 'Requiere mejoras'} ")
        print("=" * 70)


# ============================================================
# EJECUCIÓN PRINCIPAL
# ============================================================

if __name__ == "__main__":
    agente = AgenteValidacion()
    
    print("\n")
    print("=" * 70)
    print("AGENTE VALIDADOR GOVTECH HACKATHON 2026")
    print("Sistema de validación integrado - Simulador + Chroma DB")
    print("=" * 70)
    
    # Validar simulador
    simulador_ok = agente.validar_simulador()
    
    # Validar Chroma DB
    chroma_ok = agente.validar_chroma()
    
    # Generar informe final
    agente.generar_informe()