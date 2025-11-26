import os
import json
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

print('Entorno (variables clave):')
for k in ['PINECONE_API_KEY','PINECONE_INDEX_NAME','GOOGLE_API_KEY','GROQ_API_KEY','MOODLE_URL','MOODLE_TOKEN']:
    print(f"  {k}:", bool(os.getenv(k)))

import importlib.util
from pathlib import Path

def load_module_from_path(module_name: str, path: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None:
        raise ImportError(f"No se puede cargar {module_name} desde {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

try:
    # Intentar import normal
    from scripts.vector_store import VectorStoreManager
    from scripts.rag_pipeline import RAGPipeline
except Exception as e:
    print('Import normal falló, intentando cargar por ruta:', e)
    base = Path(__file__).resolve().parent
    repo_root = base.parent
    vs_path = str(repo_root / 'scripts' / 'vector_store.py')
    rp_path = str(repo_root / 'scripts' / 'rag_pipeline.py')
    try:
        vs_mod = load_module_from_path('vector_store', vs_path)
        rp_mod = load_module_from_path('rag_pipeline', rp_path)
        VectorStoreManager = vs_mod.VectorStoreManager
        RAGPipeline = rp_mod.RAGPipeline
        print('Módulos cargados por ruta OK')
    except Exception as e2:
        print('Error cargando módulos por ruta:', e2)
        raise

print('\nInicializando VectorStoreManager...')
vm = None
try:
    vm = VectorStoreManager()
    print('Index name:', vm.index_name)
except Exception as e:
    print('Error inicializando VectorStoreManager:', e)

if vm:
    try:
        print('\nProbando similarity_search (k=10) para: "tareas fecha entrega"')
        results = vm.similarity_search('tareas fecha entrega', k=10)
        print('Resultados devueltos:', len(results))
        for i, doc in enumerate(results):
            meta = getattr(doc, 'metadata', {})
            text = getattr(doc, 'page_content', '')
            print(f'-- Result {i}: source={meta.get("source")} file_path={meta.get("file_path")} page={meta.get("page")}')
    except Exception as e:
        print('Error en similarity_search:', e)

print('\nInicializando RAGPipeline...')
try:
    rp = RAGPipeline()
    print('QA chain inicializada:', bool(rp.qa_chain))
    print('\nHaciendo query de prueba: "¿qué tareas tengo?"')
    out = rp.query('¿qué tareas tengo?')
    print('Respuesta:', out.get('answer'))
    print('Fuentes:', out.get('sources'))
except Exception as e:
    print('Error con RAGPipeline:', e)
    raise
