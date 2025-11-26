"""
Gestión de Pinecone como vector store
Usa embeddings de Google Gemini
"""

import os
import json
from typing import List, Any
from langchain_pinecone import PineconeVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pinecone import Pinecone, ServerlessSpec
from langchain.schema import Document

class VectorStoreManager:
    """Gestor de vector store con Pinecone"""
    
    def __init__(self):
        """Inicializar conexión a Pinecone y embeddings"""
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            google_api_key=os.getenv("GOOGLE_API_KEY")
        )
        
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        self.index_name = os.getenv("PINECONE_INDEX_NAME", "chatbot-rag")
        
        self._ensure_index_exists()
        
        self.vector_store = PineconeVectorStore(
            index_name=self.index_name,
            embedding=self.embeddings
        )
    
    def _ensure_index_exists(self):
        """Crear índice de Pinecone si no existe"""
        try:
            existing_indexes = [index.name for index in self.pc.list_indexes()]
            
            if self.index_name not in existing_indexes:
                print(f"Creando índice: {self.index_name}")
                self.pc.create_index(
                    name=self.index_name,
                    dimension=3072,
                    metric="cosine",
                    spec=ServerlessSpec(
                        cloud="aws",
                        region="us-east-1"
                    )
                )
                print(f"Índice {self.index_name} creado")
            else:
                print(f"Índice {self.index_name} ya existe")
                
        except Exception as e:
            print(f"Error con índice Pinecone: {e}")
            raise
    
    def add_documents(self, documents: List[Document]) -> List[str]:
        """
        Agregar documentos al vector store
        
        NOTA: Ya NO es necesario concatenar metadatos manualmente aquí,
        porque ahora moodle_loader.py ya construye el page_content completo
        con toda la información estructurada incluida.
        """
        try:
            for doc in documents:
                meta = getattr(doc, 'metadata', {}) or {}
                sanitized = {}
                
                for k, v in meta.items():
                    if v is None:
                        sanitized[k] = ''
                    elif isinstance(v, (str, int, float, bool)):
                        sanitized[k] = v
                    elif isinstance(v, list):
                        sanitized[k] = [str(x) for x in v if x is not None]
                    elif isinstance(v, dict):
                        try:
                            sanitized[k] = json.dumps(v, ensure_ascii=False)
                        except Exception:
                            sanitized[k] = str(v)
                    else:
                        sanitized[k] = str(v)

                doc.metadata = sanitized

            ids = self.vector_store.add_documents(documents)
            print(f"✅ Agregados {len(ids)} documentos a Pinecone")
            return ids
        except Exception as e:
            print(f"❌ Error agregando documentos: {e}")
            raise
    
    def get_retriever(self, k: int = 4):
        """Obtener retriever para búsqueda"""
        return self.vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": k}
        )
    
    def similarity_search(self, query: str, k: int = 10):
        """Búsqueda por similitud"""
        return self.vector_store.similarity_search(query, k=k)
