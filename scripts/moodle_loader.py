"""
Loader personalizado para contenido de Moodle
Usa la API REST de Moodle
"""

import json
import os
from pathlib import Path
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime

from langchain.schema import Document

class MoodleLoader:
    """Loader para contenido de cursos Moodle"""
    
    def __init__(self):
        """Inicializar loader de Moodle"""
        self.session = requests.Session()

    def _validate_url(self, moodle_url: str) -> str:
        """Sanear y validar la URL base de Moodle."""
        if not moodle_url:
            raise ValueError("La URL de Moodle está vacía")

        url = moodle_url.strip()

        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        url = url.rstrip('/')

        if not (url.startswith('http://') or url.startswith('https://')):
            raise ValueError(f"URL de Moodle no válida: {moodle_url}")

        return url
    
    def load_course_content(
        self, 
        moodle_url: str, 
        token: str, 
        course_id: str
    ) -> List[Document]:
        """Cargar contenido de un curso de Moodle"""
        documents = []
        
        try:
            course_contents = self._get_course_contents(
                moodle_url, token, course_id
            )
            
            course_info = self._get_course_info(moodle_url, token, course_id)
            course_name = course_info.get('fullname', f'Curso {course_id}')
            
            for section in course_contents:
                section_name = section.get('name', 'Sin nombre')
                
                for module in section.get('modules', []):
                    doc = self._process_module(module, section_name, course_id, course_name, token)
                    if doc:
                        documents.append(doc)
            
            assignments = self._get_course_assignments(moodle_url, token, course_id)
            for assignment in assignments:
                doc = self._create_assignment_document(assignment, course_id, course_name)
                if doc:
                    documents.append(doc)
            
            print(f"Cargados {len(documents)} documentos de Moodle")
            return documents
            
        except Exception as e:
            print(f"Error cargando contenido de Moodle: {e}")
            raise
    
    def load_all_courses_content(
        self,
        moodle_url: str,
        token: str
    ) -> List[Document]:
        """Cargar contenido de todos los cursos del usuario"""
        documents: List[Document] = []
        try:
            moodle_url = self._validate_url(moodle_url)
            site_info = self._get_site_info(moodle_url, token)
            user_id = site_info.get('userid')
            if not user_id:
                raise ValueError("No se pudo determinar el usuario desde el token")

            courses = self._get_user_courses(moodle_url, token, user_id)
            
            courses_summary = self._create_courses_summary_document(courses)
            if courses_summary:
                documents.append(courses_summary)

            for course in courses:
                cid = str(course.get('id'))
                course_name = course.get('fullname', 'Curso sin nombre')

                course_doc = self._create_course_document(course)
                if course_doc:
                    documents.append(course_doc)

                # Contenidos del curso
                try:
                    contents = self._get_course_contents(moodle_url, token, cid)
                except Exception:
                    contents = []

                for section in contents:
                    section_name = section.get('name', 'Sin nombre')
                    for module in section.get('modules', []):
                        doc = self._process_module(module, section_name, cid, course_name, token)
                        if doc:
                            documents.append(doc)

                try:
                    assignments = self._get_course_assignments(moodle_url, token, cid)
                    for assignment in assignments:
                        doc = self._create_assignment_document(assignment, cid, course_name)
                        if doc:
                            documents.append(doc)
                except Exception as e:
                    print(f"No se pudieron cargar asignaciones del curso {cid}: {e}")

                try:
                    events = self._get_course_events(moodle_url, token, cid)
                    for event in events:
                        doc = self._create_event_document(event, cid, course_name)
                        if doc:
                            documents.append(doc)
                except Exception as e:
                    print(f"No se pudieron cargar eventos del curso {cid}: {e}")

                # Calificaciones
                try:
                    grades = self._get_course_grades(moodle_url, token, cid, user_id)
                    for grade in grades:
                        doc = self._create_grade_document(grade, cid, course_name)
                        if doc:
                            documents.append(doc)
                except Exception as e:
                    print(f"No se pudieron cargar calificaciones del curso {cid}: {e}")

                # Foros y discusiones
                try:
                    forums = self._get_course_forums(moodle_url, token, cid)
                    for forum in forums:
                        doc = self._create_forum_document(forum, cid, course_name)
                        if doc:
                            documents.append(doc)
                        
                        # Obtener discusiones del foro
                        forum_id = forum.get('id')
                        if forum_id:
                            try:
                                discussions = self._get_forum_discussions(moodle_url, token, forum_id)
                                for discussion in discussions[:10]:  # Limitar a 10 discusiones por foro
                                    disc_doc = self._create_discussion_document(
                                        discussion, 
                                        forum.get('name', 'Foro'), 
                                        cid, 
                                        course_name
                                    )
                                    if disc_doc:
                                        documents.append(disc_doc)
                            except Exception as e:
                                print(f"No se pudieron cargar discusiones del foro {forum_id}: {e}")
                except Exception as e:
                    print(f"No se pudieron cargar foros del curso {cid}: {e}")

                # Cuestionarios/Quizzes
                try:
                    quizzes = self._get_course_quizzes(moodle_url, token, cid)
                    for quiz in quizzes:
                        doc = self._create_quiz_document(quiz, cid, course_name)
                        if doc:
                            documents.append(doc)
                except Exception as e:
                    print(f"No se pudieron cargar quizzes del curso {cid}: {e}")

                # Entregas de tareas (submissions)
                try:
                    assignments = self._get_course_assignments(moodle_url, token, cid)
                    for assignment in assignments:
                        assignment_id = assignment.get('id')
                        assignment_name = assignment.get('name', 'Tarea')
                        if assignment_id:
                            try:
                                submissions = self._get_assignment_submissions(moodle_url, token, assignment_id)
                                for submission in submissions:
                                    sub_doc = self._create_submission_document(
                                        submission,
                                        assignment_name,
                                        cid,
                                        course_name
                                    )
                                    if sub_doc:
                                        documents.append(sub_doc)
                            except Exception as e:
                                print(f"No se pudieron cargar entregas de la tarea {assignment_id}: {e}")
                except Exception as e:
                    print(f"No se pudieron cargar entregas del curso {cid}: {e}")

                # Participantes del curso
                try:
                    participants = self._get_course_participants(moodle_url, token, cid)
                    if participants:
                        part_doc = self._create_participants_document(participants, cid, course_name)
                        if part_doc:
                            documents.append(part_doc)
                except Exception as e:
                    print(f"No se pudieron cargar participantes del curso {cid}: {e}")

            # Badges del usuario (solo una vez, no por curso)
            try:
                badges = self._get_user_badges(moodle_url, token, user_id)
                for badge in badges:
                    doc = self._create_badge_document(badge, user_id)
                    if doc:
                        documents.append(doc)
            except Exception as e:
                print(f"No se pudieron cargar badges del usuario: {e}")

            print(f"Cargados {len(documents)} documentos desde TODOS los cursos de Moodle")
            return documents
        except Exception as e:
            print(f"Error cargando todos los cursos de Moodle: {e}")
            raise

    def _create_courses_summary_document(self, courses: List[Dict]) -> Optional[Document]:
        """Crear un documento con el resumen de todos los cursos del usuario"""
        if not courses:
            return None
        
        content_parts = [
            "=== CURSOS EN LOS QUE ESTOY MATRICULADO ===\n",
            f"Total de cursos: {len(courses)}\n\n"
        ]
        
        for course in courses:
            course_id = course.get('id')
            course_name = course.get('fullname', 'Sin nombre')
            course_short = course.get('shortname', '')
            
            content_parts.append(f"• Curso ID {course_id}: {course_name}")
            if course_short:
                content_parts.append(f" ({course_short})")
            content_parts.append("\n")
        
        metadata = {
            'source': 'Moodle - Lista de Cursos',
            'type': 'courses_summary',
            'total_courses': len(courses),
            'course_ids': [str(c.get('id')) for c in courses]
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_course_document(self, course: Dict) -> Optional[Document]:
        """Crear un documento con información de un curso específico"""
        course_id = course.get('id')
        course_name = course.get('fullname', 'Sin nombre')
        course_short = course.get('shortname', '')
        
        content_parts = [
            f"=== INFORMACIÓN DEL CURSO ===\n",
            f"Nombre: {course_name}\n",
            f"ID: {course_id}\n"
        ]
        
        if course_short:
            content_parts.append(f"Nombre corto: {course_short}\n")
        
        metadata = {
            'source': f'Moodle - Curso {course_id}',
            'type': 'course_info',
            'course_id': str(course_id),
            'course_name': course_name,
            'course_fullname': course_name
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_assignment_document(self, assignment: Dict, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento rico con información de una tarea/asignación"""
        assignment_id = assignment.get('id')
        assignment_name = assignment.get('name', 'Tarea sin nombre')
        
        # Obtener fecha de entrega
        due_timestamp = assignment.get('duedate') or assignment.get('timedue') or 0
        due_date_str = self._format_timestamp(due_timestamp) if due_timestamp else 'Sin fecha límite'
        
        # Descripción
        description = assignment.get('intro', '') or assignment.get('description', '')
        
        content_parts = [
            f"=== TAREA / ACTIVIDAD ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Tarea: {assignment_name}\n",
            f"Fecha de entrega: {due_date_str}\n",
            f"ID de tarea: {assignment_id}\n"
        ]
        
        if description:
            content_parts.append(f"\nDescripción:\n{description}\n")
        
        metadata = {
            'source': f'Moodle - Tarea: {assignment_name}',
            'type': 'assignment',
            'course_id': str(course_id),
            'course_name': course_name,
            'course_fullname': course_name,
            'assignment_id': str(assignment_id),
            'assignment_name': assignment_name,
            'due_date': due_date_str,
            'due_timestamp': due_timestamp
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_event_document(self, event: Dict, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para eventos del calendario (exámenes, fechas importantes)"""
        event_name = event.get('name', 'Evento sin nombre')
        event_description = event.get('description', '')
        event_type = event.get('eventtype', 'event')
        
        # Fecha del evento
        time_start = event.get('timestart', 0)
        event_date_str = self._format_timestamp(time_start) if time_start else 'Sin fecha'
        
        content_parts = [
            f"=== EVENTO / EXAMEN ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Evento: {event_name}\n",
            f"Tipo: {event_type}\n",
            f"Fecha: {event_date_str}\n"
        ]
        
        if event_description:
            content_parts.append(f"\nDescripción:\n{event_description}\n")
        
        metadata = {
            'source': f'Moodle - Evento: {event_name}',
            'type': 'calendar_event',
            'course_id': str(course_id),
            'course_name': course_name,
            'event_name': event_name,
            'event_type': event_type,
            'event_date': event_date_str,
            'event_timestamp': time_start
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_grade_document(self, grade: Dict, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para una calificación"""
        item_name = grade.get('itemname', 'Elemento sin nombre')
        grade_raw = grade.get('graderaw', '')
        grade_formatted = grade.get('gradeformatted', str(grade_raw))
        feedback = grade.get('feedback', '')
        
        content_parts = [
            f"=== CALIFICACIÓN ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Elemento: {item_name}\n",
            f"Calificación: {grade_formatted}\n"
        ]
        
        if feedback:
            content_parts.append(f"\nRetroalimentación:\n{feedback}\n")
        
        metadata = {
            'source': f'Moodle - Calificación: {item_name}',
            'type': 'grade',
            'course_id': str(course_id),
            'course_name': course_name,
            'item_name': item_name,
            'grade': grade_formatted
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_forum_document(self, forum: Dict, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para un foro"""
        forum_name = forum.get('name', 'Foro sin nombre')
        forum_intro = forum.get('intro', '')
        forum_type = forum.get('type', 'general')
        
        content_parts = [
            f"=== FORO ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Foro: {forum_name}\n",
            f"Tipo: {forum_type}\n"
        ]
        
        if forum_intro:
            content_parts.append(f"\nDescripción:\n{forum_intro}\n")
        
        metadata = {
            'source': f'Moodle - Foro: {forum_name}',
            'type': 'forum',
            'course_id': str(course_id),
            'course_name': course_name,
            'forum_name': forum_name,
            'forum_id': str(forum.get('id', ''))
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_discussion_document(self, discussion: Dict, forum_name: str, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para una discusión de foro"""
        discussion_name = discussion.get('name', 'Discusión sin nombre')
        message = discussion.get('message', '')
        author = discussion.get('userfullname', 'Desconocido')
        created = discussion.get('created', 0)
        created_str = self._format_timestamp(created) if created else 'Fecha desconocida'
        
        content_parts = [
            f"=== DISCUSIÓN DE FORO ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Foro: {forum_name}\n",
            f"Tema: {discussion_name}\n",
            f"Autor: {author}\n",
            f"Fecha: {created_str}\n"
        ]
        
        if message:
            content_parts.append(f"\nMensaje:\n{message}\n")
        
        metadata = {
            'source': f'Moodle - Discusión: {discussion_name}',
            'type': 'forum_discussion',
            'course_id': str(course_id),
            'course_name': course_name,
            'forum_name': forum_name,
            'discussion_name': discussion_name,
            'author': author
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_quiz_document(self, quiz: Dict, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para un cuestionario/quiz"""
        quiz_name = quiz.get('name', 'Cuestionario sin nombre')
        quiz_intro = quiz.get('intro', '')
        time_open = quiz.get('timeopen', 0)
        time_close = quiz.get('timeclose', 0)
        time_limit = quiz.get('timelimit', 0)
        
        open_str = self._format_timestamp(time_open) if time_open else 'Sin fecha de apertura'
        close_str = self._format_timestamp(time_close) if time_close else 'Sin fecha de cierre'
        
        content_parts = [
            f"=== CUESTIONARIO / EXAMEN ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Cuestionario: {quiz_name}\n",
            f"Abre: {open_str}\n",
            f"Cierra: {close_str}\n"
        ]
        
        if time_limit:
            minutes = time_limit // 60
            content_parts.append(f"Tiempo límite: {minutes} minutos\n")
        
        if quiz_intro:
            content_parts.append(f"\nDescripción:\n{quiz_intro}\n")
        
        metadata = {
            'source': f'Moodle - Quiz: {quiz_name}',
            'type': 'quiz',
            'course_id': str(course_id),
            'course_name': course_name,
            'quiz_name': quiz_name,
            'quiz_id': str(quiz.get('id', '')),
            'time_open': open_str,
            'time_close': close_str
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_submission_document(self, submission: Dict, assignment_name: str, course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento para una entrega de tarea"""
        status = submission.get('status', 'unknown')
        time_created = submission.get('timecreated', 0)
        time_modified = submission.get('timemodified', 0)
        
        created_str = self._format_timestamp(time_created) if time_created else 'Desconocida'
        modified_str = self._format_timestamp(time_modified) if time_modified else 'No modificada'
        
        content_parts = [
            f"=== ENTREGA DE TAREA ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Tarea: {assignment_name}\n",
            f"Estado: {status}\n",
            f"Enviada: {created_str}\n",
            f"Última modificación: {modified_str}\n"
        ]
        
        metadata = {
            'source': f'Moodle - Entrega: {assignment_name}',
            'type': 'submission',
            'course_id': str(course_id),
            'course_name': course_name,
            'assignment_name': assignment_name,
            'status': status,
            'submitted': created_str
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_participants_document(self, participants: List[Dict], course_id: str, course_name: str) -> Optional[Document]:
        """Crear un documento con la lista de participantes del curso"""
        if not participants:
            return None
        
        content_parts = [
            f"=== PARTICIPANTES DEL CURSO ===\n",
            f"Curso: {course_name} (ID: {course_id})\n",
            f"Total de participantes: {len(participants)}\n\n"
        ]
        
        teachers = []
        students = []
        
        for participant in participants:
            fullname = participant.get('fullname', 'Sin nombre')
            roles = participant.get('roles', [])
            
            # Clasificar por rol
            is_teacher = any('teacher' in str(role.get('shortname', '')).lower() or 
                           'editingteacher' in str(role.get('shortname', '')).lower() 
                           for role in roles)
            
            if is_teacher:
                teachers.append(fullname)
            else:
                students.append(fullname)
        
        if teachers:
            content_parts.append(f"Profesores ({len(teachers)}):\n")
            for teacher in teachers:
                content_parts.append(f"  • {teacher}\n")
            content_parts.append("\n")
        
        if students:
            content_parts.append(f"Estudiantes ({len(students)}):\n")
            # Limitar a primeros 50 para no hacer el documento muy grande
            for student in students[:50]:
                content_parts.append(f"  • {student}\n")
            if len(students) > 50:
                content_parts.append(f"  ... y {len(students) - 50} más\n")
        
        metadata = {
            'source': f'Moodle - Participantes: {course_name}',
            'type': 'participants',
            'course_id': str(course_id),
            'course_name': course_name,
            'total_participants': len(participants),
            'teachers_count': len(teachers),
            'students_count': len(students)
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _create_badge_document(self, badge: Dict, user_id: int) -> Optional[Document]:
        """Crear un documento para un badge/insignia"""
        badge_name = badge.get('name', 'Insignia sin nombre')
        badge_description = badge.get('description', '')
        date_issued = badge.get('dateissued', 0)
        issued_str = self._format_timestamp(date_issued) if date_issued else 'Fecha desconocida'
        
        content_parts = [
            f"=== INSIGNIA / BADGE ===\n",
            f"Insignia: {badge_name}\n",
            f"Obtenida: {issued_str}\n"
        ]
        
        if badge_description:
            content_parts.append(f"\nDescripción:\n{badge_description}\n")
        
        metadata = {
            'source': f'Moodle - Badge: {badge_name}',
            'type': 'badge',
            'badge_name': badge_name,
            'date_issued': issued_str,
            'user_id': str(user_id)
        }
        
        return Document(
            page_content="".join(content_parts),
            metadata=self._sanitize_metadata(metadata)
        )

    def _format_timestamp(self, timestamp: int) -> str:
        """Convertir timestamp Unix a formato legible"""
        try:
            dt = datetime.utcfromtimestamp(int(timestamp))
            return dt.strftime('%Y-%m-%d %H:%M:%S UTC')
        except:
            return str(timestamp)

    def _get_course_events(self, moodle_url: str, token: str, course_id: str) -> List[Dict]:
        """Obtener eventos del calendario del curso"""
        try:
            # Usar core_calendar_get_action_events_by_courses
            result = self._call_ws(
                moodle_url, 
                token, 
                'core_calendar_get_action_events_by_courses',
                {
                    'courseids[0]': course_id
                }
            )
            
            if isinstance(result, dict) and 'events' in result:
                return result['events']
            return []
        except Exception as e:
            print(f"Error obteniendo eventos del curso {course_id}: {e}")
            return []

    def _get_course_grades(self, moodle_url: str, token: str, course_id: str, user_id: int) -> List[Dict]:
        """Obtener calificaciones del estudiante en el curso"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'gradereport_user_get_grade_items',
                {
                    'courseid': course_id,
                    'userid': user_id
                }
            )
            
            if isinstance(result, dict) and 'usergrades' in result:
                grades = []
                for usergrade in result['usergrades']:
                    for item in usergrade.get('gradeitems', []):
                        grades.append(item)
                return grades
            return []
        except Exception as e:
            print(f"Error obteniendo calificaciones del curso {course_id}: {e}")
            return []

    def _get_course_forums(self, moodle_url: str, token: str, course_id: str) -> List[Dict]:
        """Obtener foros del curso"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'mod_forum_get_forums_by_courses',
                {
                    'courseids[0]': course_id
                }
            )
            
            if isinstance(result, list):
                return result
            return []
        except Exception as e:
            print(f"Error obteniendo foros del curso {course_id}: {e}")
            return []

    def _get_forum_discussions(self, moodle_url: str, token: str, forum_id: int) -> List[Dict]:
        """Obtener discusiones de un foro"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'mod_forum_get_forum_discussions',
                {
                    'forumid': forum_id
                }
            )
            
            if isinstance(result, dict) and 'discussions' in result:
                return result['discussions']
            return []
        except Exception as e:
            print(f"Error obteniendo discusiones del foro {forum_id}: {e}")
            return []

    def _get_course_quizzes(self, moodle_url: str, token: str, course_id: str) -> List[Dict]:
        """Obtener cuestionarios/quizzes del curso"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'mod_quiz_get_quizzes_by_courses',
                {
                    'courseids[0]': course_id
                }
            )
            
            if isinstance(result, dict) and 'quizzes' in result:
                return result['quizzes']
            return []
        except Exception as e:
            print(f"Error obteniendo quizzes del curso {course_id}: {e}")
            return []

    def _get_assignment_submissions(self, moodle_url: str, token: str, assignment_id: int) -> List[Dict]:
        """Obtener entregas de una tarea"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'mod_assign_get_submissions',
                {
                    'assignmentids[0]': assignment_id
                }
            )
            
            if isinstance(result, dict) and 'assignments' in result:
                submissions = []
                for assignment in result['assignments']:
                    for submission in assignment.get('submissions', []):
                        submissions.append(submission)
                return submissions
            return []
        except Exception as e:
            print(f"Error obteniendo entregas de la tarea {assignment_id}: {e}")
            return []

    def _get_course_participants(self, moodle_url: str, token: str, course_id: str) -> List[Dict]:
        """Obtener participantes del curso"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'core_enrol_get_enrolled_users',
                {
                    'courseid': course_id
                }
            )
            
            if isinstance(result, list):
                return result
            return []
        except Exception as e:
            print(f"Error obteniendo participantes del curso {course_id}: {e}")
            return []

    def _get_user_badges(self, moodle_url: str, token: str, user_id: int) -> List[Dict]:
        """Obtener badges/insignias del usuario"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'core_badges_get_user_badges',
                {
                    'userid': user_id
                }
            )
            
            if isinstance(result, dict) and 'badges' in result:
                return result['badges']
            return []
        except Exception as e:
            print(f"Error obteniendo badges del usuario {user_id}: {e}")
            return []

    def _get_course_info(self, moodle_url: str, token: str, course_id: str) -> Dict:
        """Obtener información detallada de un curso"""
        try:
            result = self._call_ws(
                moodle_url,
                token,
                'core_course_get_courses',
                {
                    'options[ids][0]': course_id
                }
            )
            
            if isinstance(result, list) and len(result) > 0:
                return result[0]
            return {'id': course_id, 'fullname': f'Curso {course_id}'}
        except Exception:
            return {'id': course_id, 'fullname': f'Curso {course_id}'}
    
    def _get_course_contents(
        self, 
        moodle_url: str, 
        token: str, 
        course_id: str
    ) -> List[Dict]:
        """Obtener contenidos del curso vía API"""
        endpoint = f"{moodle_url}/webservice/rest/server.php"
        
        params = {
            'wstoken': token,
            'wsfunction': 'core_course_get_contents',
            'moodlewsrestformat': 'json',
            'courseid': course_id
        }
        
        response = self.session.get(endpoint, params=params)
        response.raise_for_status()
        
        return response.json()

    def _call_ws(self, moodle_url: str, token: str, wsfunction: str, params: Dict = None) -> Any:
        """Llamada genérica a server.php de Moodle"""
        endpoint = f"{moodle_url}/webservice/rest/server.php"
        base_params = {
            'wstoken': token,
            'wsfunction': wsfunction,
            'moodlewsrestformat': 'json'
        }
        if params:
            base_params.update(params)

        resp = self.session.get(endpoint, params=base_params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def _download_file(self, fileurl: str, token: str, dest_dir: Path) -> Optional[str]:
        """Descargar archivo desde Moodle"""
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            params = {'token': token}
            resp = self.session.get(fileurl, params=params, stream=True, timeout=60)
            resp.raise_for_status()

            fn = None
            cd = resp.headers.get('content-disposition')
            if cd and 'filename=' in cd:
                fn = cd.split('filename=')[-1].strip('"')
            if not fn:
                fn = Path(fileurl).name or 'file'

            local_path = dest_dir / fn
            with open(local_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            return str(local_path)
        except Exception:
            return None

    def _get_course_assignments(self, moodle_url: str, token: str, course_id: str) -> List[Dict]:
        """Obtener asignaciones del curso"""
        try:
            res = self._call_ws(
                moodle_url, 
                token, 
                'mod_assign_get_assignments',
                {'courseids[0]': course_id}
            )
            
            if isinstance(res, dict) and 'courses' in res:
                for course in res['courses']:
                    if str(course.get('id')) == str(course_id):
                        return course.get('assignments', [])
            return []
        except Exception as e:
            print(f"Error obteniendo asignaciones: {e}")
            return []
    
    def _get_site_info(self, moodle_url: str, token: str) -> Dict:
        """Obtener información del sitio y del usuario"""
        endpoint = f"{moodle_url}/webservice/rest/server.php"
        params = {
            'wstoken': token,
            'wsfunction': 'core_webservice_get_site_info',
            'moodlewsrestformat': 'json'
        }
        response = self.session.get(endpoint, params=params)
        response.raise_for_status()
        return response.json()
    
    def _get_user_courses(self, moodle_url: str, token: str, user_id: int) -> List[Dict]:
        """Listar cursos en los que está matriculado el usuario"""
        endpoint = f"{moodle_url}/webservice/rest/server.php"
        params = {
            'wstoken': token,
            'wsfunction': 'core_enrol_get_users_courses',
            'moodlewsrestformat': 'json',
            'userid': user_id
        }
        response = self.session.get(endpoint, params=params)
        response.raise_for_status()
        return response.json()

    def get_user_courses(self, moodle_url: str, token: str) -> List[Dict]:
        """Devuelve la lista de cursos del usuario"""
        moodle_url = self._validate_url(moodle_url)
        site_info = self._get_site_info(moodle_url, token)
        user_id = site_info.get('userid')
        if not user_id:
            raise ValueError("No se pudo determinar el usuario desde el token")

        courses = self._get_user_courses(moodle_url, token, user_id)
        return courses
    
    def _process_module(
        self, 
        module: Dict, 
        section_name: str, 
        course_id: str,
        course_name: str,
        token: Optional[str] = None
    ) -> Optional[Document]:
        """Procesar un módulo de Moodle"""
        try:
            module_name = module.get('name', 'Sin nombre')
            module_type = module.get('modname', 'unknown')
            module_id = module.get('id')
            module_url = module.get('url', '')
            
            content_parts = [
                f"=== RECURSO / ACTIVIDAD ===\n",
                f"Curso: {course_name} (ID: {course_id})\n",
                f"Sección: {section_name}\n",
                f"Tipo: {module_type}\n",
                f"Nombre: {module_name}\n"
            ]
            
            # Agregar descripción según tipo
            description = module.get('description', '')
            if description:
                content_parts.append(f"\nDescripción:\n{description}\n")
            
            # Extraer archivos adjuntos
            files: List[str] = []
            local_files: List[str] = []
            for c in module.get('contents', []) or []:
                fileurl = c.get('fileurl') or c.get('filename')
                if fileurl:
                    files.append(str(fileurl))
                    if token:
                        try:
                            dest_dir = Path(__file__).resolve().parent.parent / 'data' / 'moodle_files' / str(course_id)
                            lp = self._download_file(str(fileurl), token, dest_dir)
                            if lp:
                                local_files.append(lp)
                                content_parts.append(f"Archivo: {Path(lp).name}\n")
                        except Exception:
                            pass

            content = "".join(content_parts)
            
            if content:
                metadata = {
                    'source': f"Moodle - {course_name} - {section_name}",
                    'type': 'module',
                    'course_id': str(course_id),
                    'course_name': course_name,
                    'course_fullname': course_name,
                    'section': section_name,
                    'module_name': module_name,
                    'module_type': module_type,
                    'module_id': str(module_id),
                    'module_url': module_url,
                    'files': files,
                    'local_files': local_files
                }

                return Document(
                    page_content=content,
                    metadata=self._sanitize_metadata(metadata)
                )

        except Exception as e:
            print(f"Error procesando módulo: {e}")
            return None

    def _sanitize_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Convertir metadata a tipos soportados por Pinecone"""
        sanitized: Dict[str, Any] = {}
        for k, v in (metadata or {}).items():
            if v is None:
                sanitized[k] = ''
            elif isinstance(v, (str, int, float, bool)):
                sanitized[k] = v
            elif isinstance(v, list):
                list_vals = [str(x) for x in v if x is not None]
                sanitized[k] = list_vals
            elif isinstance(v, dict):
                try:
                    sanitized[k] = json.dumps(v, ensure_ascii=False)
                except Exception:
                    sanitized[k] = str(v)
            else:
                sanitized[k] = str(v)

        return sanitized
