"""
Logger para registrar tiempos de respuesta del chatbot en Excel
Guarda cada interacción con timestamp, pregunta, tiempo de respuesta y modo (texto/audio)
"""

import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional
import os

class ResponseLogger:
    """Logger para tiempos de respuesta del chatbot"""
    
    def __init__(self, log_file: Optional[str] = None):
        """
        Inicializar logger
        
        Args:
            log_file: Ruta al archivo Excel. Si no se especifica, usa data/response_times.xlsx
        """
        if log_file is None:
            # Usar carpeta data/ por defecto
            data_dir = Path(__file__).resolve().parent.parent / 'data'
            data_dir.mkdir(parents=True, exist_ok=True)
            self.log_file = data_dir / 'response_times.xlsx'
        else:
            self.log_file = Path(log_file)
        
        # Crear archivo si no existe
        self._initialize_file()
    
    def _initialize_file(self):
        """Crear archivo Excel con columnas si no existe"""
        if not self.log_file.exists():
            df = pd.DataFrame(columns=[
                'timestamp',
                'fecha_hora',
                'modo_entrada',  # 'texto' o 'audio'
                'pregunta',
                'tiempo_respuesta_segundos',
                'tiempo_stt_segundos',  # Solo para audio
                'tiempo_generacion_segundos',
                'tokens_usados',  # Opcional, si disponible
                'fuentes_consultadas'
            ])
            df.to_excel(self.log_file, index=False, engine='openpyxl')
            print(f"📊 Archivo de log creado: {self.log_file}")
    
    def log_response(
        self,
        question: str,
        total_time: float,
        input_mode: str = 'texto',
        stt_time: Optional[float] = None,
        generation_time: Optional[float] = None,
        tokens_used: Optional[int] = None,
        sources: Optional[list] = None
    ):
        """
        Registrar una respuesta del chatbot
        
        Args:
            question: Pregunta del usuario
            total_time: Tiempo total de respuesta en segundos
            input_mode: 'texto' o 'audio'
            stt_time: Tiempo de transcripción (solo para audio)
            generation_time: Tiempo de generación de respuesta
            tokens_used: Número de tokens usados (opcional)
            sources: Lista de fuentes consultadas
        """
        try:
            # Leer archivo existente
            try:
                df = pd.read_excel(self.log_file, engine='openpyxl')
            except Exception:
                # Si hay error leyendo, crear uno nuevo
                df = pd.DataFrame(columns=[
                    'timestamp', 'fecha_hora', 'modo_entrada', 'pregunta',
                    'tiempo_respuesta_segundos', 'tiempo_stt_segundos',
                    'tiempo_generacion_segundos', 'tokens_usados', 'fuentes_consultadas'
                ])
            
            # Crear nueva fila
            now = datetime.now()
            new_row = {
                'timestamp': now.timestamp(),
                'fecha_hora': now.strftime('%Y-%m-%d %H:%M:%S'),
                'modo_entrada': input_mode,
                'pregunta': question[:200],  # Limitar longitud
                'tiempo_respuesta_segundos': round(total_time, 3),
                'tiempo_stt_segundos': round(stt_time, 3) if stt_time else None,
                'tiempo_generacion_segundos': round(generation_time, 3) if generation_time else None,
                'tokens_usados': tokens_used,
                'fuentes_consultadas': ', '.join(sources[:3]) if sources else ''
            }
            
            # Agregar fila
            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            
            # Guardar
            df.to_excel(self.log_file, index=False, engine='openpyxl')
            
            print(f"⏱️ Respuesta registrada: {total_time:.3f}s ({input_mode})")
            
        except Exception as e:
            print(f"⚠️ Error registrando respuesta: {e}")
    
    def get_statistics(self) -> dict:
        """
        Obtener estadísticas de tiempos de respuesta
        
        Returns:
            Dict con estadísticas (promedio, min, max, etc.)
        """
        try:
            df = pd.read_excel(self.log_file, engine='openpyxl')
            
            if df.empty:
                return {"message": "No hay datos registrados"}
            
            stats = {
                'total_consultas': len(df),
                'consultas_texto': len(df[df['modo_entrada'] == 'texto']),
                'consultas_audio': len(df[df['modo_entrada'] == 'audio']),
                'tiempo_promedio': round(df['tiempo_respuesta_segundos'].mean(), 3),
                'tiempo_minimo': round(df['tiempo_respuesta_segundos'].min(), 3),
                'tiempo_maximo': round(df['tiempo_respuesta_segundos'].max(), 3),
                'tiempo_promedio_texto': round(
                    df[df['modo_entrada'] == 'texto']['tiempo_respuesta_segundos'].mean(), 3
                ) if len(df[df['modo_entrada'] == 'texto']) > 0 else None,
                'tiempo_promedio_audio': round(
                    df[df['modo_entrada'] == 'audio']['tiempo_respuesta_segundos'].mean(), 3
                ) if len(df[df['modo_entrada'] == 'audio']) > 0 else None,
            }
            
            return stats
            
        except Exception as e:
            return {"error": str(e)}
    
    def clear_logs(self):
        """Limpiar todos los logs"""
        self._initialize_file()
        print("🗑️ Logs limpiados")
