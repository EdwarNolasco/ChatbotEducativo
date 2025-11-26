"""
Pipeline RAG principal usando LangChain
Gestiona recuperación y generación de respuestas
"""

import os
import time
from typing import List, Dict, Optional
import json
from pathlib import Path
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains.base import Chain
from langchain.prompts import PromptTemplate
from langchain_groq import ChatGroq
from vector_store import VectorStoreManager

class RAGPipeline:
    """Pipeline RAG para recuperación y generación de respuestas"""
    
    def __init__(self):
        """Inicializar pipeline RAG"""
        # Configurar LLM de Groq
        self.llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.3,
            groq_api_key=os.getenv("GROQ_API_KEY"),
            max_tokens=1024
        )
        
        # Inicializar vector store
        self.vector_store_manager = VectorStoreManager()
        
        # Template de prompt optimizado para educación
        self.prompt_template = PromptTemplate(
            # Usar la variable 'input' porque la nueva create_retrieval_chain pasa {'input': ...}
            template="""Eres un asistente educativo experto y amigable. Tu objetivo es ayudar a estudiantes a comprender el material del curso.

Contexto del curso:
{context}

Pregunta del estudiante: {input}

Instrucciones:
- Proporciona una respuesta clara, precisa y educativa
- Usa ejemplos cuando sea apropiado
- Si la información no está en el contexto, indícalo honestamente
- Mantén un tono amigable y motivador
- Estructura tu respuesta de forma clara

Respuesta:""",
            input_variables=["context", "input"]
        )
        
        # Crear cadena de QA (anotada como Chain para autocompletado en el editor)
        self.qa_chain: Optional[Chain] = None
        self._initialize_qa_chain()
    
    def _initialize_qa_chain(self):
        """Inicializar cadena de QA con retriever"""
        try:
            retriever = self.vector_store_manager.get_retriever(k=10)
            # Crear la cadena de combinación de documentos equivalente a chain_type='stuff'
            question_answer_chain = create_stuff_documents_chain(self.llm, self.prompt_template)

            # Crear la cadena de recuperación moderna
            self.qa_chain = create_retrieval_chain(retriever, question_answer_chain)
        except Exception as e:
            print(f"Error inicializando QA chain: {e}")
            self.qa_chain = None
    
    def query(self, question: str) -> Dict[str, any]:
        """
        Procesar pregunta y generar respuesta
        
        Args:
            question: Pregunta del usuario
            
        Returns:
            Dict con respuesta, fuentes y tiempo de generación
        """
        start_time = time.time()
        
        # Si la QA chain no está inicializada, intentar responder desde la caché
        if not self.qa_chain:
            cached = self._load_course_cache()
            if cached and any(x in question.lower() for x in ["curso", "cursos", "matricula", "asignatura"]):
                # Responder con la lista de cursos en caché
                lines = [f"- [{c.get('id')}] {c.get('fullname')}" for c in cached]
                generation_time = time.time() - start_time
                return {
                    "answer": "Lista de cursos en caché:\n" + "\n".join(lines),
                    "sources": ["cache:moodle_courses.json"],
                    "generation_time": generation_time
                }

            generation_time = time.time() - start_time
            return {
                "answer": "El sistema de búsqueda vectorial no está listo. Por favor, indexa documentos o sincroniza Moodle (sincronizar todos los cursos).",
                "sources": [],
                "generation_time": generation_time
            }

        # Intentar usar la cadena RAG normalmente
        try:
            # invoke on the new retrieval chain expects {'input': ...}
            result = self.qa_chain.invoke({"input": question})

            # Extraer fuentes
            sources = []
            source_docs = []
            if "source_documents" in result:
                for doc in result["source_documents"]:
                    source_docs.append(doc)
                    source_info = doc.metadata.get("source", "Documento desconocido")
                    if source_info not in sources:
                        sources.append(source_info)

            # Si la chain no devolvió documentos fuente, hacer una búsqueda directa
            # para poder proporcionar citas/snippets al usuario.
            if not sources:
                try:
                    docs = self.vector_store_manager.similarity_search(question, k=10)
                    snippet_sources = []
                    for d in docs:
                        source_docs.append(d)
                        meta = getattr(d, 'metadata', {}) or {}
                        src = meta.get('source', 'Documento desconocido')
                        snippet = (getattr(d, 'page_content', '') or '')[:400]
                        snippet_sources.append({'source': src, 'snippet': snippet})
                        if src not in sources:
                            sources.append(src)
                except Exception:
                    snippet_sources = []
            else:
                snippet_sources = []

            # Si no hay documentos recuperados, intentar la caché local como fallback
            no_sources = len(sources) == 0
            # el resultado puede venir en diferentes llaves según la chain/version
            text_result = None
            if isinstance(result, dict):
                text_result = result.get("result") or result.get("output") or result.get("answer") or result.get("text")
            else:
                try:
                    text_result = str(result)
                except Exception:
                    text_result = None
            if no_sources or not text_result:
                cached = self._load_course_cache()
                if cached and any(x in question.lower() for x in ["curso", "cursos", "matricula", "asignatura"]):
                    lines = [f"- [{c.get('id')}] {c.get('fullname')}" for c in cached]
                    generation_time = time.time() - start_time
                    return {
                        "answer": "Lista de cursos en caché:\n" + "\n".join(lines),
                        "sources": ["cache:moodle_courses.json"],
                        "generation_time": generation_time
                    }

            # Construir resumen estructurado a partir de metadata y snippets
            try:
                # Cargar caché de cursos para resolver course_id -> course_name
                cached_courses = self._load_course_cache() or []
                course_map = {str(c.get('id')): c.get('fullname') for c in cached_courses}

                details = []
                for d in source_docs:
                    meta = getattr(d, 'metadata', {}) or {}
                    assignment = meta.get('assignment_name') or meta.get('title') or meta.get('name') or ''
                    due = meta.get('due_date') or meta.get('duedate') or ''
                    cid = str(meta.get('course_id') or meta.get('course') or '')
                    # Preferir nombre resuelto desde caché, luego metadata 'course_fullname',
                    # luego 'course_name' y finalmente 'source'
                    course_name = course_map.get(cid) if cid else None
                    if not course_name:
                        course_name = meta.get('course_fullname') or meta.get('course_name') or meta.get('source')

                    snippet = (getattr(d, 'page_content', '') or '')[:800]

                    if assignment or due or course_name or snippet:
                        details.append({
                            'course_name': course_name or '',
                            'course_id': cid or '',
                            'assignment_name': assignment or '',
                            'due_date': due or '',
                            'snippet': snippet
                        })
            except Exception:
                details = []

            composed_answer = (text_result or str(result))
            
            generation_time = time.time() - start_time

            return {
                "answer": composed_answer,
                "sources": sources[:3],
                "source_snippets": snippet_sources,
                "found_items": details,
                "generation_time": generation_time
            }

        except Exception as e:
            # En caso de error con la cadena RAG, tratar de responder desde caché si aplica
            cached = self._load_course_cache()
            if cached and any(x in question.lower() for x in ["curso", "cursos", "matricula", "asignatura"]):
                lines = [f"- [{c.get('id')}] {c.get('fullname')}" for c in cached]
                generation_time = time.time() - start_time
                return {
                    "answer": "Lista de cursos en caché:\n" + "\n".join(lines),
                    "sources": ["cache:moodle_courses.json"],
                    "generation_time": generation_time
                }

            generation_time = time.time() - start_time
            return {
                "answer": f"Error procesando la pregunta: {str(e)}",
                "sources": [],
                "generation_time": generation_time
            }

    def _load_course_cache(self) -> List[Dict]:
        """Intentar cargar `data/moodle_courses.json` y devolver la lista de cursos si existe."""
        try:
            cache_file = Path(__file__).resolve().parent.parent / 'data' / 'moodle_courses.json'
            if cache_file.exists():
                with open(cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass
        return []
    
    def update_vector_store(self):
        """Actualizar vector store con nuevos documentos"""
        self._initialize_qa_chain()
