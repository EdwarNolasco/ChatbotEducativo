"""
Manejador de audio para STT y TTS
STT: Groq Whisper-large-v3
TTS: Web Speech API del navegador (implementado en frontend)
"""

import os
from groq import Groq

class AudioHandler:
    """Manejador de conversión de voz a texto para accesibilidad"""
    
    def __init__(self):
        """Inicializar cliente de Groq para STT"""
        # Cliente Groq para STT
        self.groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    
    def speech_to_text(self, audio_file_path: str) -> str:
        """
        Convertir audio a texto usando Whisper de Groq
        
        Args:
            audio_file_path: Ruta al archivo de audio (wav, mp3, ogg, etc.)
            
        Returns:
            Texto transcrito
        """
        try:
            with open(audio_file_path, "rb") as audio_file:
                transcription = self.groq_client.audio.transcriptions.create(
                    file=audio_file,
                    model="whisper-large-v3",
                    language="es",  # Español para cursos educativos
                    response_format="text",
                    temperature=0.0  # Mayor precisión
                )
            
            return transcription.strip()
            
        except Exception as e:
            print(f"Error en STT (Whisper): {e}")
            raise
    
    # Esto elimina la necesidad de:
    # - Llamadas a API de Gemini TTS
    # - Generación de archivos WAV temporales
    # - Procesamiento y almacenamiento de audio
    # Resultado: Respuestas MUCHO más rápidas (varios segundos de ahorro)
    
    def validate_audio_file(self, file_path: str) -> bool:
        """
        Validar que el archivo de audio existe y tiene formato soportado
        
        Args:
            file_path: Ruta al archivo de audio
            
        Returns:
            True si el archivo es válido
        """
        if not os.path.exists(file_path):
            return False
        
        supported_formats = ['.wav', '.mp3', '.ogg', '.flac', '.m4a']
        file_extension = os.path.splitext(file_path)[1].lower()
        
        return file_extension in supported_formats
