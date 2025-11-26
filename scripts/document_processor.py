"""
Procesador de documentos usando loaders de LangChain
Soporta PDF, Word, PPTX, HTML y más
"""

import os
from typing import List
from pathlib import Path
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    UnstructuredWordDocumentLoader,
    UnstructuredPowerPointLoader,
    UnstructuredHTMLLoader,
    TextLoader
)
from vector_store import VectorStoreManager
from moodle_loader import MoodleLoader
from langchain.schema import Document

class DocumentProcessor:
    """Procesador de documentos con soporte multi-formato"""
    
    def __init__(self):
        """Inicializar procesador de documentos"""
        self.vector_store = VectorStoreManager()
        self.moodle_loader = MoodleLoader()
        
        # Configurar text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        # Mapeo de extensiones a loaders
        self.loader_map = {
            '.pdf': PyPDFLoader,
            '.docx': UnstructuredWordDocumentLoader,
            '.doc': UnstructuredWordDocumentLoader,
            '.pptx': UnstructuredPowerPointLoader,
            '.ppt': UnstructuredPowerPointLoader,
            '.html': UnstructuredHTMLLoader,
            '.htm': UnstructuredHTMLLoader,
            '.txt': TextLoader
        }
        
        self.processed_docs = []
    
    def process_document(self, file_path: str) -> bool:
        """
        Procesar un documento y agregarlo al vector store
        
        Args:
            file_path: Ruta al archivo
            
        Returns:
            True si se procesó exitosamente
        """
        try:
            # Obtener extensión del archivo
            file_ext = Path(file_path).suffix.lower()
            
            # Seleccionar loader apropiado
            if file_ext not in self.loader_map:
                raise ValueError(f"Formato no soportado: {file_ext}")
            
            loader_class = self.loader_map[file_ext]
            loader = loader_class(file_path)
            
            # Cargar documento
            documents = loader.load()
            
            # Agregar metadata
            for doc in documents:
                doc.metadata["source"] = Path(file_path).name
                doc.metadata["file_type"] = file_ext
            
            # Dividir en chunks
            chunks = self.text_splitter.split_documents(documents)
            
            # Agregar al vector store
            self.vector_store.add_documents(chunks)
            
            # Guardar referencia
            self.processed_docs.append(file_path)
            
            print(f"Procesado: {Path(file_path).name} ({len(chunks)} chunks)")
            return True
            
        except Exception as e:
            print(f"Error procesando {file_path}: {e}")
            return False
    
    def process_directory(self, directory_path: str) -> int:
        """
        Procesar todos los documentos en un directorio
        
        Args:
            directory_path: Ruta al directorio
            
        Returns:
            Número de documentos procesados
        """
        processed_count = 0
        
        for file_path in Path(directory_path).rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in self.loader_map:
                if self.process_document(str(file_path)):
                    processed_count += 1
        
        return processed_count
    
    def sync_moodle(self, moodle_url: str, token: str, course_id: str):
        """
        Sincronizar contenido desde Moodle
        
        Args:
            moodle_url: URL de Moodle
            token: Token de API
            course_id: ID del curso
        """
        try:
            # Cargar contenido de Moodle
            documents = self.moodle_loader.load_course_content(
                moodle_url, token, course_id
            )
            
            # Dividir en chunks
            chunks = self.text_splitter.split_documents(documents)
            
            # Agregar al vector store
            self.vector_store.add_documents(chunks)
            
            print(f"Sincronizado Moodle: {len(chunks)} chunks")
            # Además, intentar guardar asignaciones (assignments) del curso en caché
            try:
                assignments = self.moodle_loader._get_course_assignments(moodle_url, token, course_id)
                self._save_assignments_cache(assignments)
            except Exception:
                # no bloquear el flujo principal por errores en caché de assignments
                pass

            # Indexar assignments (si existen) como documentos separados para que
            # nombres, fechas y descripciones queden embebidos y sean recuperables.
            try:
                assigns = self.moodle_loader._get_course_assignments(moodle_url, token, course_id)
                assign_docs = []
                for a in (assigns or []):
                    assignment_name = a.get('name') or a.get('assignment_name') or ''
                    due = self._normalize_due_date(a.get('duedate') or a.get('timedue') or a.get('time'))
                    desc = a.get('description') or a.get('intro') or ''
                    aid = a.get('id')

                    content = f"Assignment: {assignment_name}\nCourse ID: {course_id}\nDue: {due}\n\nDescription:\n{desc}"
                    meta = {
                        'source': f"assignment:{aid}",
                        'assignment_id': aid,
                        'assignment_name': assignment_name,
                        'due_date': due,
                        'course_id': course_id
                    }
                    try:
                        assign_docs.append(Document(page_content=content, metadata=meta))
                    except Exception:
                        # fallback: ignorar si no se puede crear el document
                        pass

                if assign_docs:
                    self.vector_store.add_documents(assign_docs)
            except Exception:
                # no bloquear el flujo principal por errores en indexado de assignments
                pass
            
        except Exception as e:
            print(f"Error sincronizando Moodle: {e}")
            raise
    
    def sync_moodle_all(self, moodle_url: str, token: str):
        """
        Sincronizar contenido de TODOS los cursos del usuario autenticado
        """
        try:
            documents = self.moodle_loader.load_all_courses_content(moodle_url, token)
            # Dividir en chunks
            chunks = self.text_splitter.split_documents(documents)
            # Agregar al vector store
            self.vector_store.add_documents(chunks)
            print(f"Sincronizado Moodle (todos los cursos): {len(chunks)} chunks")
        except Exception as e:
            print(f"Error sincronizando Moodle (todos los cursos): {e}")
            raise

        # Además, guardar una caché local con la lista de cursos para que el
        # chatbot pueda consultarla rápidamente sin depender únicamente del
        # índice de vectores o de documentos ya ingestados.
        try:
            courses = self.get_moodle_courses(moodle_url, token)
            # crear carpeta data si no existe
            from pathlib import Path
            cache_dir = Path(__file__).resolve().parent.parent / 'data'
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / 'moodle_courses.json'
            import json
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(courses, f, ensure_ascii=False, indent=2)
            print(f"Caché de cursos guardada en: {cache_file}")
            # Guardar también assignments (tareas) para todos los cursos en una caché estructurada
            try:
                all_assignments = []
                for c in courses:
                    cid = str(c.get('id'))
                    try:
                        assigns = self.moodle_loader._get_course_assignments(moodle_url, token, cid)
                    except Exception:
                        assigns = []
                    for a in (assigns or []):
                        # normalizar campos básicos
                        ad = {
                            'assignment_id': a.get('id'),
                            'assignment_name': a.get('name') or a.get('assignment_name') or '',
                            'course_id': cid,
                            'due_date': self._normalize_due_date(a.get('duedate') or a.get('timedue') or a.get('time')), 
                            'description': a.get('description') or a.get('intro') or '',
                            'url': a.get('url') or a.get('fileurl') or ''
                        }
                        all_assignments.append(ad)

                assigns_file = cache_dir / 'moodle_assignments.json'
                with open(assigns_file, 'w', encoding='utf-8') as fa:
                    json.dump(all_assignments, fa, ensure_ascii=False, indent=2)
                print(f"Caché de assignments guardada en: {assigns_file}")
            except Exception as e:
                print(f"Aviso: no se pudo guardar caché de assignments: {e}")
        except Exception as e:
            print(f"Aviso: no se pudo guardar caché de cursos: {e}")

    def get_moodle_courses(self, moodle_url: str, token: str) -> list:
        """Devuelve la lista de cursos asociados al token (sin cargar contenidos).

        Útil para responder preguntas del tipo "¿Cuántos cursos estoy llevando?"
        """
        try:
            courses = self.moodle_loader.get_user_courses(moodle_url, token)
            print(f"Encontrados {len(courses)} cursos para el usuario (token).")
            return courses
        except Exception as e:
            print(f"Error obteniendo cursos de Moodle: {e}")
            raise

    def index_downloaded_files(self, data_dir: str = None) -> int:
        """Buscar archivos descargados en data/moodle_files and indexarlos.

        - data_dir: ruta base (por defecto data/moodle_files en workspace)
        - Devuelve el número de documentos agregados.
        """
        try:
            from pathlib import Path
            base = Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent / 'data' / 'moodle_files'
            if not base.exists():
                print(f"No existe directorio de archivos descargados: {base}")
                return 0

            added = 0
            # recorrer por curso
            for course_dir in base.iterdir():
                if not course_dir.is_dir():
                    continue
                for file_path in course_dir.rglob('*'):
                    if not file_path.is_file():
                        continue
                    ext = file_path.suffix.lower()
                    loader_class = self.loader_map.get(ext)
                    if not loader_class:
                        # intentar cargar como texto si no hay loader
                        try:
                            txt_loader = TextLoader(str(file_path), encoding='utf-8')
                            docs = txt_loader.load()
                        except Exception:
                            continue
                    else:
                        try:
                            loader = loader_class(str(file_path))
                            docs = loader.load()
                        except Exception as e:
                            print(f"No se pudo cargar {file_path}: {e}")
                            continue

                    # añadir metadata adicional y dividir
                    for d in docs:
                        d.metadata['source'] = file_path.name
                        d.metadata['file_path'] = str(file_path)

                    chunks = self.text_splitter.split_documents(docs)
                    self.vector_store.add_documents(chunks)
                    added += len(chunks)

            print(f"Indexados {added} chunks desde archivos descargados en {base}")
            return added
        except Exception as e:
            print(f"Error indexando archivos descargados: {e}")
            raise
    
    def get_document_count(self) -> int:
        """Obtener número de documentos procesados"""
        return len(self.processed_docs)

    def _normalize_due_date(self, val):
        """Normalizar posibles valores de due date.

        - Si es un entero (timestamp en segundos), convertir a ISO 8601.
        - Si ya es string, devolver tal cual.
        - Si es falsy, devolver ''.
        """
        try:
            if val is None or val == '':
                return ''
            # algunos campos vienen como strings numéricas
            if isinstance(val, str) and val.isdigit():
                val = int(val)
            if isinstance(val, (int, float)):
                # asumir timestamp en segundos
                from datetime import datetime
                return datetime.utcfromtimestamp(int(val)).isoformat() + 'Z'
            # fallback: str
            return str(val)
        except Exception:
            return str(val)

    def _save_assignments_cache(self, assignments):
        """Guardar una lista de assignments (tal cual devuelve Moodle) en data/moodle_assignments.json

        Convertimos a una forma simple y legible.
        """
        try:
            from pathlib import Path
            cache_dir = Path(__file__).resolve().parent.parent / 'data'
            cache_dir.mkdir(parents=True, exist_ok=True)
            out = []
            for a in (assignments or []):
                out.append({
                    'assignment_id': a.get('id'),
                    'assignment_name': a.get('name') or a.get('assignment_name') or '',
                    'course_id': a.get('course') or a.get('courseid') or '',
                    'due_date': self._normalize_due_date(a.get('duedate') or a.get('timedue') or a.get('time')),
                    'description': a.get('description') or a.get('intro') or '',
                    'url': a.get('url') or a.get('fileurl') or ''
                })

            assigns_file = cache_dir / 'moodle_assignments.json'
            import json
            with open(assigns_file, 'w', encoding='utf-8') as fa:
                json.dump(out, fa, ensure_ascii=False, indent=2)
            print(f"Caché de assignments guardada en: {assigns_file}")
        except Exception as e:
            print(f"Error guardando caché de assignments: {e}")
