# 🎓 Chatbot RAG Educativo

Sistema de chatbot RAG (Retrieval-Augmented Generation) diseñado para cursos educativos con accesibilidad integrada.

## ✨ Características

- 📚 **Indexación automática** de múltiples formatos (PDF, Word, PPTX, HTML)
- 🌐 **Integración con Moodle** vía API REST
- 🧠 **RAG Pipeline** con LangChain
- 🎤 **Entrada por voz** (STT con Whisper)
- 🔊 **Salida por voz** (TTS)
- 🎨 **Interfaz accesible** con Streamlit

## 🏗️ Arquitectura

\`\`\`
┌─────────────┐
│  Streamlit  │  Frontend accesible
└──────┬──────┘
       │
┌──────▼──────┐
│ RAG Pipeline│  Orquestación
└──────┬──────┘
       │
   ┌───┴───┬────────┬──────────┐
   │       │        │          │
┌──▼───┐ ┌▼────┐ ┌─▼──────┐ ┌─▼────┐
│Docs  │ │Moodle│ │Pinecone│ │Audio │
│Proc. │ │Load. │ │Vector  │ │Hand. │
└──────┘ └──────┘ └────────┘ └──────┘
\`\`\`

## 🚀 Instalación

### 1. Clonar repositorio

\`\`\`bash
git clone <repo-url>
cd educational-rag-chatbot
\`\`\`

### 2. Instalar dependencias

\`\`\`bash
pip install -r requirements.txt
\`\`\`

### 3. Configurar variables de entorno

\`\`\`bash
cp .env.example .env
# Editar .env con tus API keys
\`\`\`

### 4. Ejecutar aplicación

\`\`\`bash
streamlit run scripts/app.py
\`\`\`

## 🔑 API Keys Necesarias

### Groq (LLM y STT)
1. Visita [console.groq.com](https://console.groq.com)
2. Crea una cuenta y genera un API key
3. Agrega a `.env`: `GROQ_API_KEY=gsk_...`

### Google Gemini (Embeddings)
1. Visita [makersuite.google.com](https://makersuite.google.com/app/apikey)
2. Genera un API key
3. Agrega a `.env`: `GOOGLE_API_KEY=AIza...`

### Pinecone (Vector Store)
1. Visita [app.pinecone.io](https://app.pinecone.io)
2. Crea un índice serverless
3. Agrega a `.env`: `PINECONE_API_KEY=...`

### Moodle (Opcional)
1. En tu instancia Moodle: Administración → Plugins → Servicios web
2. Habilita servicios web y genera token
3. Agrega a `.env`: `MOODLE_URL` y `MOODLE_TOKEN`

## 📖 Uso

### Subir documentos

1. Usa el sidebar para subir archivos (PDF, DOCX, PPTX, HTML)
2. Haz clic en "Procesar Documentos"
3. Espera la confirmación de indexación

### Sincronizar Moodle

1. Ingresa URL de Moodle, token y ID del curso
2. Haz clic en "Sincronizar Moodle"
3. El contenido se indexará automáticamente

### Hacer preguntas

**Texto:**
- Escribe tu pregunta en el chat
- Recibe respuesta con fuentes

**Voz:**
- Activa "Entrada por voz"
- Sube archivo de audio
- El sistema transcribirá y responderá

### Escuchar respuestas

- Marca "Escuchar respuesta" para TTS
- El audio se generará automáticamente

## 🛠️ Personalización

### Ajustar chunking

En `document_processor.py`:

\`\`\`python
self.text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,      # Tamaño de chunk
    chunk_overlap=200,    # Solapamiento
)
\`\`\`

### Cambiar modelo LLM

En `rag_pipeline.py`:

\`\`\`python
self.llm = ChatGroq(
    model="llama-3.3-70b-versatile",  # Cambiar modelo
    temperature=0.3,                   # Ajustar creatividad
)
\`\`\`

### Modificar prompt

En `rag_pipeline.py`, edita `self.prompt_template`

## 🎯 Casos de Uso

- 📚 **Asistente de estudio**: Responde preguntas sobre material del curso
- 🔍 **Búsqueda semántica**: Encuentra información relevante rápidamente
- ♿ **Accesibilidad**: Estudiantes con discapacidades visuales o de lectura
- 🌍 **Multilingüe**: Soporta múltiples idiomas (configurable)

## 🐛 Solución de Problemas

### Error de conexión a Pinecone
- Verifica que el API key sea correcto
- Asegúrate de que el índice exista
- Revisa la región del índice

### Error procesando documentos
- Verifica que el formato sea soportado
- Instala dependencias de `unstructured`: `pip install unstructured[local-inference]`

### Error de transcripción
- Verifica formato de audio (WAV, MP3, OGG)
- Asegúrate de que el archivo no esté corrupto

## 📚 Recursos

- [LangChain Docs](https://python.langchain.com/)
- [Groq API](https://console.groq.com/docs)
- [Pinecone Docs](https://docs.pinecone.io/)
- [Streamlit Docs](https://docs.streamlit.io/)

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Por favor:

1. Fork el repositorio
2. Crea una rama para tu feature
3. Commit tus cambios
4. Push y crea un Pull Request

## 📄 Licencia

MIT License - Libre para uso educativo y comercial

## 💡 Próximas Mejoras

- [ ] Soporte para más formatos (videos, audios)
- [ ] Integración con más LMS (Canvas, Blackboard)
- [ ] Análisis de sentimiento en preguntas
- [ ] Dashboard de analytics
- [ ] Modo offline
- [ ] Exportar conversaciones

---

**Desarrollado con ❤️ para educación inclusiva**
