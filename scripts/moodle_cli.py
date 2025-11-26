"""
CLI mínimo para interactuar con MoodleLoader / DocumentProcessor
Uso:
  python scripts/moodle_cli.py list-courses --url <moodle_url> --token <token>

El comando intentará leer la caché (`data/moodle_courses.json`) si existe;
si se pasa --live, consultará Moodle en vivo.
"""
import argparse
import json
from importlib import import_module
from pathlib import Path


def load_cache():
    cache_file = Path(__file__).resolve().parent.parent / 'data' / 'moodle_courses.json'
    if cache_file.exists():
        with open(cache_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def main():
    parser = argparse.ArgumentParser(description='Moodle CLI')
    sub = parser.add_subparsers(dest='cmd')

    p_list = sub.add_parser('list-courses', help='Listar cursos')
    p_list.add_argument('--url', '-u', required=False, help='Moodle URL')
    p_list.add_argument('--token', '-t', required=False, help='Token de Moodle')
    p_list.add_argument('--live', action='store_true', help='Forzar consulta en vivo a Moodle')

    p_sync = sub.add_parser('sync-all', help='Sincronizar todos los cursos y (opcional) indexar archivos descargados')
    p_sync.add_argument('--url', '-u', required=True, help='Moodle URL')
    p_sync.add_argument('--token', '-t', required=True, help='Token de Moodle')
    p_sync.add_argument('--index-files', action='store_true', help='Indexar automáticamente los archivos descargados (pdf/docx/pptx/txt)')

    args = parser.parse_args()

    if args.cmd == 'list-courses':
        # intentar leer caché si no se solicita --live
        if not args.live:
            cache = load_cache()
            if cache is not None:
                print(f"Cursos desde caché ({len(cache)}):")
                for c in cache:
                    print(f"- [{c.get('id')}] {c.get('fullname')}")
                return

        # si llegamos aquí, necesitamos consultar en vivo
        if not args.url or not args.token:
            print('Para --live debes indicar --url y --token')
            return

        try:
            dp_mod = import_module('scripts.document_processor')
            dp = dp_mod.DocumentProcessor()
            courses = dp.get_moodle_courses(args.url, args.token)
            print(f"Cursos (consulta en vivo) encontrados: {len(courses)}")
            for c in courses:
                print(f"- [{c.get('id')}] {c.get('fullname')}")
        except Exception as e:
            print(f"Error obteniendo cursos: {e}")
    else:
        parser.print_help()

    if args.cmd == 'sync-all':
        # Ejecutar sincronización completa
        try:
            dp_mod = import_module('scripts.document_processor')
            dp = dp_mod.DocumentProcessor()
            print('Iniciando sincronización de TODOS los cursos...')
            dp.sync_moodle_all(args.url, args.token)
            print('Sincronización completa.')
            if args.index_files:
                print('Indexando archivos descargados...')
                try:
                    dp.index_downloaded_files()
                    print('Indexación de archivos finalizada.')
                except Exception as e:
                    print(f'Error indexando archivos: {e}')
        except Exception as e:
            print(f'Error durante sync-all: {e}')


if __name__ == '__main__':
    main()
