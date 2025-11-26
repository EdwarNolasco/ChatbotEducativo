"""
Frontend Streamlit para el Chatbot RAG Educativo
Incluye entrada/salida por texto y voz, gestión de archivos
TTS usando Web Speech API del navegador (más rápido)
"""

import json
import streamlit as st
import os
import hashlib
import time
from pathlib import Path
import tempfile
from dotenv import load_dotenv
from scripts.rag_pipeline import RAGPipeline
from audio_handler import AudioHandler
from document_processor import DocumentProcessor
from scripts.response_logger import ResponseLogger

# Cargar variables de entorno desde .env
load_dotenv()

# Configuración de la página
st.set_page_config(
    page_title="Chatbot RAG Educativo",
    page_icon="🎓",
    layout="wide"
)

# Inicializar componentes en session_state
if 'rag_pipeline' not in st.session_state:
    st.session_state.rag_pipeline = RAGPipeline()
    
if 'audio_handler' not in st.session_state:
    st.session_state.audio_handler = AudioHandler()
    
if 'doc_processor' not in st.session_state:
    st.session_state.doc_processor = DocumentProcessor()

if 'response_logger' not in st.session_state:
    st.session_state.response_logger = ResponseLogger()
    
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

if 'audio_processed' not in st.session_state:
    st.session_state.audio_processed = False
if 'last_audio_hash' not in st.session_state:
    st.session_state.last_audio_hash = None

if 'last_spoken_index' not in st.session_state:
    st.session_state.last_spoken_index = -1

if 'audio_key' not in st.session_state:
    st.session_state.audio_key = 0

def inject_speech_synthesis():
    """Inyectar JavaScript para síntesis de voz automática en el navegador"""
    # Obtener el índice del último mensaje del asistente
    last_assistant_msg = None
    last_index = -1
    for i in range(len(st.session_state.chat_history) - 1, -1, -1):
        if st.session_state.chat_history[i]["role"] == "assistant":
            last_assistant_msg = st.session_state.chat_history[i]["content"]
            last_index = i
            break
    
    # Solo hablar si hay un mensaje nuevo que no se ha hablado antes
    if last_assistant_msg and last_index > st.session_state.last_spoken_index:
        st.session_state.last_spoken_index = last_index
        
        # Escapar comillas y saltos de línea para JavaScript
        text_to_speak = last_assistant_msg.replace('\\', '\\\\').replace("'", "\\'").replace('\n', ' ')
        
        speech_js = f"""
        <script>
        (function() {{
            // Verificar si el navegador soporta Web Speech API
            if ('speechSynthesis' in window) {{
                // Cancelar cualquier síntesis en curso
                window.speechSynthesis.cancel();
                
                // Crear utterance con el texto de la respuesta
                const utterance = new SpeechSynthesisUtterance('{text_to_speak}');
                
                // Configurar voz en español
                utterance.lang = 'es-ES';
                utterance.rate = 1.0;  // Velocidad normal
                utterance.pitch = 1.0; // Tono normal
                utterance.volume = 1.0; // Volumen máximo
                
                // Intentar seleccionar una voz en español
                const voices = window.speechSynthesis.getVoices();
                const spanishVoice = voices.find(voice => voice.lang.startsWith('es'));
                if (spanishVoice) {{
                    utterance.voice = spanishVoice;
                }}
                
                // Pequeño delay para asegurar que el navegador esté listo
                setTimeout(() => {{
                    window.speechSynthesis.speak(utterance);
                }}, 100);
                
                // Eventos para debug (opcional)
                utterance.onstart = () => console.log('[TTS] Iniciando síntesis de voz');
                utterance.onend = () => console.log('[TTS] Síntesis completada');
                utterance.onerror = (e) => console.error('[TTS] Error:', e);
            }} else {{
                console.warn('[TTS] Web Speech API no soportada en este navegador');
            }}
        }})();
        </script>
        """
        
        st.components.v1.html(speech_js, height=0)

def inject_audio_control():
    """Inyectar JS para controlar la grabación con la tecla Ctrl"""
    js = """
    <script>
    (function() {
        if (window.parent.audioControlAttached) return;
        
        window.parent.document.addEventListener('keydown', function(e) {
            if (e.key === ' ' && !e.repeat) {
                const audioWidget = window.parent.document.querySelector('[data-testid="stAudioInput"]');
                if (audioWidget) {
                    const btn = audioWidget.querySelector('button');
                    if (btn) {
                        btn.click();
                    }
                }
            }
        });
        
        window.parent.audioControlAttached = true;
    })();
    </script>
    """
    st.components.v1.html(js, height=0)

def inject_custom_styles():
    """Inyectar CSS para personalizar la apariencia"""
    st.markdown("""
        <style>
        /* Aumentar el tamaño del botón de grabación */
        [data-testid="stAudioInput"] button {
            transform: scale(1.2);
            margin: 0.5rem;
        }
        </style>
    """, unsafe_allow_html=True)

# Título y descripción
st.title("Chatbot RAG Educativo")
st.markdown("**Asistente inteligente con accesibilidad integrada**")

# Sidebar para configuración y gestión de documentos
with st.sidebar:
    st.header("Configuración")
    
    with st.expander("Estadísticas de Rendimiento"):
        if st.button("Ver Estadísticas"):
            stats = st.session_state.response_logger.get_statistics()
            if "error" in stats:
                st.error(f"Error: {stats['error']}")
            elif "message" in stats:
                st.info(stats["message"])
            else:
                st.metric("Total de Consultas", stats['total_consultas'])
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Consultas de Texto", stats['consultas_texto'])
                with col2:
                    st.metric("Consultas de Audio", stats['consultas_audio'])
                
                st.metric("Tiempo Promedio (todos)", f"{stats['tiempo_promedio']}s")
                
                if stats['tiempo_promedio_texto']:
                    st.metric("Tiempo Promedio (texto)", f"{stats['tiempo_promedio_texto']}s")
                if stats['tiempo_promedio_audio']:
                    st.metric("Tiempo Promedio (audio)", f"{stats['tiempo_promedio_audio']}s")
                
                col3, col4 = st.columns(2)
                with col3:
                    st.metric("Tiempo Mínimo", f"{stats['tiempo_minimo']}s")
                with col4:
                    st.metric("Tiempo Máximo", f"{stats['tiempo_maximo']}s")
        
        if st.button("Limpiar Estadísticas"):
            st.session_state.response_logger.clear_logs()
            st.success("Estadísticas limpiadas")
    
    st.divider()
    
    # Sección de carga de documentos
    st.subheader("Gestión de Documentos")
    
    uploaded_files = st.file_uploader(
        "Subir archivos del curso",
        type=['pdf', 'docx', 'pptx', 'html', 'txt'],
        accept_multiple_files=True,
        help="Sube documentos para indexar en la base de conocimiento"
    )
    
    if uploaded_files:
        if st.button("Procesar Documentos"):
            with st.spinner("Procesando documentos..."):
                for uploaded_file in uploaded_files:
                    # Guardar archivo temporalmente
                    with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded_file.name).suffix) as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        tmp_path = tmp_file.name
                    
                    try:
                        # Procesar documento
                        st.session_state.doc_processor.process_document(tmp_path)
                        st.success(f" {uploaded_file.name} procesado")
                    except Exception as e:
                        st.error(f"Error procesando {uploaded_file.name}: {str(e)}")
                    finally:
                        # Limpiar archivo temporal
                        os.unlink(tmp_path)
                
                # Actualizar índice vectorial
                st.session_state.rag_pipeline.update_vector_store()
                st.success("Base de conocimiento actualizada")

    st.divider()
    
    # Sección de Moodle
    st.subheader("Integración Moodle")
    moodle_url = st.text_input("URL de Moodle", placeholder="https://moodle.ejemplo.com")
    moodle_token = st.text_input("Token de API", type="password")
    course_id = st.text_input("ID del Curso (solo para curso específico)", placeholder="123")
    
    col_m1, col_m2 = st.columns(2)
    with col_m1:
        if st.button("Sincronizar 1 curso"):
            if moodle_url and moodle_token and course_id:
                with st.spinner("Sincronizando curso de Moodle..."):
                    try:
                        st.session_state.doc_processor.sync_moodle(
                            moodle_url, moodle_token, course_id
                        )
                        st.session_state.rag_pipeline.update_vector_store()
                        st.success("Curso de Moodle sincronizado")
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
            else:
                st.warning("Completa URL, Token e ID de Curso")
    with col_m2:
        if st.button("Sincronizar TODOS"):
            if moodle_url and moodle_token:
                with st.spinner("Sincronizando todos los cursos de Moodle..."):
                    try:
                        st.session_state.doc_processor.sync_moodle_all(
                            moodle_url, moodle_token
                        )
                        st.session_state.rag_pipeline.update_vector_store()
                        st.success("Todos los cursos sincronizados")
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
            else:
                st.warning("Completa URL y Token")


    # Mostrar cursos desde caché y opciones adicionales
    st.markdown("---")
    st.subheader("📚 Mis cursos")
    cache_file = Path(__file__).resolve().parent.parent / 'data' / 'moodle_courses.json'
    cached = None
    if cache_file.exists():
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cached = json.load(f)
        except Exception:
            cached = None

    if cached:
        st.write(f"Cursos ({len(cached)}):")
        for c in cached:
            st.write(f"- [{c.get('id')}] {c.get('fullname')}")
    else:
        st.info("ℹ️ No hay caché de cursos. Sincroniza para obtener la lista.")

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Mostrar en vivo"):
            if moodle_url and moodle_token:
                with st.spinner("Consultando Moodle en vivo..."):
                    try:
                        courses = st.session_state.doc_processor.get_moodle_courses(moodle_url, moodle_token)
                        st.write(f"Cursos encontrados: {len(courses)}")
                        for c in courses:
                            st.write(f"- [{c.get('id')}] {c.get('fullname')}")
                    except Exception as e:
                        st.error(f"Error: {e}")
            else:
                st.warning("Indica URL y Token")
    with col_b:
        if st.button("Sincronizar e indexar"):
            if moodle_url and moodle_token:
                with st.spinner("Sincronizando e indexando..."):
                    try:
                        st.session_state.doc_processor.sync_moodle_all(moodle_url, moodle_token)
                        st.session_state.doc_processor.index_downloaded_files()
                        st.session_state.rag_pipeline.update_vector_store()
                        st.success("Sincronización e indexación completadas")
                    except Exception as e:
                        st.error(f"Error: {e}")
            else:
                st.warning("Indica URL y Token")

# Área principal de chat
st.header("Conversación")

# Mostrar historial de chat
chat_container = st.container()
with chat_container:
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and "response_time" in message:
                st.caption(f"Tiempo de respuesta: {message['response_time']:.3f}s")
            if "sources" in message and message["sources"]:
                with st.expander("Fuentes consultadas"):
                    for i, source in enumerate(message["sources"], 1):
                        st.markdown(f"**{i}.** {source}")

st.divider()

# Selector de modo de entrada
col1, col2 = st.columns([4, 1])
with col1:
    st.markdown("Haz tu pregunta")
with col2:
    input_mode = st.toggle("🎤 Audio", help="Activa para usar entrada de voz", value=True)

if input_mode:
    # Modo audio activado
    audio_input = st.audio_input("🎤 Graba tu pregunta", key=f"audio_recorder_{st.session_state.audio_key}")
    inject_audio_control()
    inject_custom_styles()
    user_input = None
    # Resetear el hash cuando el usuario limpia/borra la grabación manualmente
    if not audio_input:
        st.session_state.last_audio_hash = None

else:
    # Modo texto activado
    audio_input = None
    user_input = st.chat_input("✏️ Escribe tu pregunta aquí...")

# Procesar entrada de audio
if audio_input:
    try:
        audio_bytes = audio_input.getvalue()
        audio_hash = hashlib.sha256(audio_bytes).hexdigest()

        # Solo procesar si es una nueva grabación
        if audio_hash != st.session_state.get('last_audio_hash'):
            total_start_time = time.time()
            
            with st.spinner("Transcribiendo tu pregunta..."):
                stt_start_time = time.time()
                
                # Guardar audio temporalmente
                with tempfile.NamedTemporaryFile(delete=False, suffix='.wav') as tmp_audio:
                    tmp_audio.write(audio_bytes)
                    tmp_audio_path = tmp_audio.name

                # Transcribir con Whisper de Groq
                transcription = st.session_state.audio_handler.speech_to_text(tmp_audio_path)

                # Limpiar archivo temporal
                os.unlink(tmp_audio_path)
                
                stt_time = time.time() - stt_start_time

                # Procesar la pregunta transcrita
                if transcription:
                    # Agregar pregunta del usuario al historial
                    st.session_state.chat_history.append({
                        "role": "user",
                        "content": transcription,
                        "sources": None
                    })

                    # Generar respuesta del RAG
                    with st.spinner("Generando respuesta..."):
                        response = st.session_state.rag_pipeline.query(transcription)
                        
                        total_time = time.time() - total_start_time
                        generation_time = response.get("generation_time", 0)

                        # El TTS del navegador se encargará de leerlo automáticamente
                        st.session_state.chat_history.append({
                            "role": "assistant",
                            "content": response["answer"],
                            "sources": response.get("sources", []),
                            "response_time": total_time
                        })
                        
                        st.session_state.response_logger.log_response(
                            question=transcription,
                            total_time=total_time,
                            input_mode='audio',
                            stt_time=stt_time,
                            generation_time=generation_time,
                            sources=response.get("sources", [])
                        )

                        # Guardar hash para no reprocesar la misma grabación
                        st.session_state.last_audio_hash = audio_hash
                        
                        # Incrementar key para limpiar el input de audio
                        st.session_state.audio_key += 1

                        # Forzar rerun para actualizar UI y activar TTS
                        st.rerun()

    except Exception as e:
        st.error(f"Error procesando audio: {str(e)}")
        st.exception(e)
        st.session_state.last_audio_hash = None

# Procesar pregunta del usuario (texto)
if user_input:
    total_start_time = time.time()
    
    # Agregar mensaje del usuario al historial
    st.session_state.chat_history.append({
        "role": "user",
        "content": user_input,
        "sources": None
    })
    
    # Generar respuesta
    with st.spinner("Generando respuesta..."):
        try:
            # Obtener respuesta del RAG
            response = st.session_state.rag_pipeline.query(user_input)
            
            total_time = time.time() - total_start_time
            generation_time = response.get("generation_time", 0)
            
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": response["answer"],
                "sources": response.get("sources", []),
                "response_time": total_time
            })
            
            st.session_state.response_logger.log_response(
                question=user_input,
                total_time=total_time,
                input_mode='texto',
                generation_time=generation_time,
                sources=response.get("sources", [])
            )
            
            st.rerun()
            
        except Exception as e:
            st.error(f"Error generando respuesta: {str(e)}")
            st.exception(e)

# Esto reproduce automáticamente la última respuesta del asistente
if input_mode and st.session_state.chat_history:
    inject_speech_synthesis()

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>🎓 Chatbot RAG Educativo | Accesible e Inclusivo</p>
    <p><small>Powered by LangChain, Pinecone, Groq, Google Gemini & Web Speech API</small></p>
</div>
""", unsafe_allow_html=True)