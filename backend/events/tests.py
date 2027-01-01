from django.conf import settings
from django.db import connection
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta
from django.utils import timezone
from datetime import datetime
from zoneinfo import ZoneInfo
from django.core.management import call_command
from .niveles import obtener_resumen_nivel_usuario
from django.core.cache import cache
from unittest.mock import patch
from rest_framework.throttling import ScopedRateThrottle
from .cursos_schema import extraer_mapa_bloques_curso
from .views import CheckinPinView
from .folios import obtener_o_crear_folio_actividad, obtener_o_crear_folio_evento, obtener_o_crear_folio_cinco_exposiciones
from accounts.models import Instructor, Usuario, Alumno, Externo, HorarioClase, VinculoAlumno
from .models import (
    Actividad,
    ActividadExpositor,
    ActividadResponsable,
    AsistenciaActividad,
    Folio,
    HistorialXP,
    InscripcionMacro,
    InvitacionExpositor,
    MacroEvento,
    Notificacion,
    SolicitudExpositor,
    AsistenciaCorreccion
)

REST_SIN_THROTTLE = {
    **settings.REST_FRAMEWORK,
    'DEFAULT_THROTTLE_CLASSES': [],
}

MODELOS_NO_GESTIONADOS = [
    MacroEvento,
    Actividad,
    ActividadResponsable,
    ActividadExpositor,
    InscripcionMacro,
    SolicitudExpositor,
    AsistenciaActividad,
    HistorialXP,
    Folio,
    Notificacion,
    InvitacionExpositor,
    AsistenciaCorreccion
]


def asegurar_tablas_events_en_memoria():
    existentes = set(connection.introspection.table_names())
    with connection.schema_editor() as editor:
        for modelo in MODELOS_NO_GESTIONADOS:
            if modelo._meta.db_table not in existentes:
                editor.create_model(modelo)


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class NoBorradoYCierreNoDestructivoTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='admin.ev@cancun.tecnm.mx', nombre_completo='Admin Eventos')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        Instructor.objects.create(
            usuario=self.admin,
            numero_control='INS-EV1',
            procedencia='ITC',
            departamento='Sistemas',
            especialidad='UNIX',
            grado_academico='Maestría',
        )
        refresh = RefreshToken.for_user(self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_delete_macro_evento_cancela_logicamente_sin_borrar(self):
        evento = MacroEvento.objects.create(
            titulo='Semana de Ingeniería',
            estado='publicado',
            creado_por=self.admin,
        )

        res = self.client.delete(f'/api/superadmin/macro-eventos/{evento.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['estado'], 'cancelado')

        evento.refresh_from_db()
        self.assertEqual(evento.estado, 'cancelado')

        # Intentar cancelar de nuevo o editar un cancelado queda bloqueado
        res_dup = self.client.delete(f'/api/superadmin/macro-eventos/{evento.id}/')
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_actividad_cancela_logicamente_sin_borrar(self):
        evento = MacroEvento.objects.create(titulo='Contenedor Test', estado='publicado', creado_por=self.admin)
        act = Actividad.objects.create(
            macro_evento=evento,
            titulo='Taller Git',
            tipo='Taller',
            estado='publicada',
            creado_por=self.admin,
        )

        res = self.client.delete(f'/api/superadmin/actividades/{act.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['estado'], 'cancelado')

        act.refresh_from_db()
        self.assertEqual(act.estado, 'cancelada')

    def test_finalizar_macro_evento_sin_hijas_activas_no_exige_confirmacion(self):
        evento = MacroEvento.objects.create(titulo='Evento Historico', estado='publicado', creado_por=self.admin)
        hija_fin = Actividad.objects.create(
            macro_evento=evento, titulo='Ya Finalizada', tipo='Taller', estado='finalizada', creado_por=self.admin
        )
        hija_canc = Actividad.objects.create(
            macro_evento=evento, titulo='Ya Cancelada', tipo='Foro', estado='cancelada', creado_por=self.admin
        )
        hija_borr = Actividad.objects.create(
            macro_evento=evento, titulo='En Borrador', tipo='Curso', estado='borrador', creado_por=self.admin
        )

        res = self.client.patch(
            f'/api/superadmin/macro-eventos/{evento.id}/',
            {'estado': 'finalizado'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        evento.refresh_from_db()
        hija_fin.refresh_from_db()
        hija_canc.refresh_from_db()
        hija_borr.refresh_from_db()
        self.assertEqual(evento.estado, 'finalizado')
        self.assertEqual(hija_fin.estado, 'finalizada')
        self.assertEqual(hija_canc.estado, 'cancelada')
        self.assertEqual(hija_borr.estado, 'borrador')

    def test_finalizar_macro_evento_con_hijas_activas_devuelve_409_sin_confirmacion(self):
        ahora = timezone.now()
        evento = MacroEvento.objects.create(
            titulo='Semana UNIX Activa',
            estado='publicado',
            fecha_inicio=ahora - timedelta(days=1),
            fecha_fin=ahora + timedelta(days=2),
            creado_por=self.admin,
        )
        alumno_postulante = Usuario.objects.create_user(email='post@cancun.tecnm.mx', nombre_completo='Postulante')
        alumno_postulante.rol = 'Alumno'
        alumno_postulante.save()

        hija_recl = Actividad.objects.create(
            macro_evento=evento,
            titulo='Foro Reclutando',
            tipo='Foro',
            estado='reclutando',
            fecha_fin=ahora + timedelta(days=1),
            creado_por=self.admin,
        )
        SolicitudExpositor.objects.create(
            actividad=hija_recl,
            usuario=alumno_postulante,
            tema_propuesto='Linux Kernel',
            objetivo_platica='Intro al kernel',
            estado='pendiente',
        )
        hija_curso = Actividad.objects.create(
            macro_evento=evento,
            titulo='Curso Bash',
            tipo='Curso',
            estado='publicada',
            creado_por=self.admin,
        )

        res = self.client.patch(
            f'/api/superadmin/macro-eventos/{evento.id}/',
            {'estado': 'finalizado'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res.data['codigo'], 'confirmacion_cierre_requerida')
        self.assertTrue(res.data['requiere_confirmacion'])
        self.assertEqual(res.data['resumen_impacto']['total_afectadas'], 2)
        self.assertEqual(res.data['resumen_impacto']['reclutando_a_cancelar'], 1)
        self.assertEqual(res.data['resumen_impacto']['cursos_a_finalizar'], 1)
        self.assertEqual(res.data['resumen_impacto']['solicitudes_pendientes_a_rechazar'], 1)

        # Nada se modificó antes de confirmar
        evento.refresh_from_db()
        hija_recl.refresh_from_db()
        hija_curso.refresh_from_db()
        self.assertEqual(evento.estado, 'publicado')
        self.assertEqual(hija_recl.estado, 'reclutando')
        self.assertEqual(hija_curso.estado, 'publicada')

    def test_finalizar_macro_evento_confirmado_aplica_cierre_selectivo_dec_038(self):
        ahora = timezone.now()
        fecha_fin_taller = ahora + timedelta(hours=6)
        evento = MacroEvento.objects.create(
            titulo='Semana Ingenieria Cierre',
            estado='publicado',
            fecha_inicio=ahora - timedelta(days=1),
            fecha_fin=ahora + timedelta(days=1),
            creado_por=self.admin,
        )

        alumno_pend = Usuario.objects.create_user(email='pend@cancun.tecnm.mx', nombre_completo='Pendiente')
        alumno_pend.rol = 'Alumno'
        alumno_pend.save()

        alumno_aprob = Usuario.objects.create_user(email='aprob@cancun.tecnm.mx', nombre_completo='Aprobado')
        alumno_aprob.rol = 'Alumno'
        alumno_aprob.save()

        # 1-3. Estados que NO deben tocarse
        hija_fin = Actividad.objects.create(
            macro_evento=evento, titulo='Finalizada Previa', tipo='Taller', estado='finalizada', creado_por=self.admin
        )
        hija_canc = Actividad.objects.create(
            macro_evento=evento, titulo='Cancelada Previa', tipo='Taller', estado='cancelada', creado_por=self.admin
        )
        hija_borr = Actividad.objects.create(
            macro_evento=evento, titulo='Borrador Interno', tipo='Curso', estado='borrador', creado_por=self.admin
        )

        # 4. Reclutando -> cancelada + auto-rechazo solo de pendientes
        hija_recl = Actividad.objects.create(
            macro_evento=evento, titulo='Foro Abierto', tipo='Foro', estado='reclutando', creado_por=self.admin
        )
        sol_pend = SolicitudExpositor.objects.create(
            actividad=hija_recl,
            usuario=alumno_pend,
            tema_propuesto='Docker',
            objetivo_platica='Contenedores',
            estado='pendiente',
        )
        sol_aprob = SolicitudExpositor.objects.create(
            actividad=hija_recl,
            usuario=alumno_aprob,
            tema_propuesto='FreeBSD',
            objetivo_platica='Servidores',
            estado='aprobada',
            revisado_por=self.admin,
            revisado_at=ahora,
        )

        # 5. Curso publicado -> finalizada conservando alumno en 'cursando'
        hija_curso = Actividad.objects.create(
            macro_evento=evento, titulo='Curso Python', tipo='Curso', estado='publicada', creado_por=self.admin
        )
        asist_curso = AsistenciaActividad.objects.create(
            usuario=alumno_pend, actividad=hija_curso, metodo='inscripcion', estado='cursando'
        )

        # 6. Taller en_curso y Foro publicado -> finalizada preservando fecha_fin (+24 h)
        hija_taller = Actividad.objects.create(
            macro_evento=evento,
            titulo='Taller Redes',
            tipo='Taller',
            estado='en_curso',
            fecha_fin=fecha_fin_taller,
            creado_por=self.admin,
        )
        hija_foro = Actividad.objects.create(
            macro_evento=evento,
            titulo='Foro Seguridad',
            tipo='Foro',
            estado='publicada',
            fecha_fin=fecha_fin_taller,
            creado_por=self.admin,
        )

        res = self.client.patch(
            f'/api/superadmin/macro-eventos/{evento.id}/',
            {'estado': 'finalizado', 'confirmar_cierre_activas': True},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['resumen_cierre']['reclutando_canceladas'], 1)
        self.assertEqual(res.data['resumen_cierre']['solicitudes_pendientes_rechazadas'], 1)
        self.assertEqual(res.data['resumen_cierre']['cursos_finalizados'], 1)
        self.assertEqual(res.data['resumen_cierre']['presenciales_finalizados'], 2)

        for obj in (
            evento, hija_fin, hija_canc, hija_borr, hija_recl,
            sol_pend, sol_aprob, hija_curso, asist_curso, hija_taller, hija_foro,
        ):
            obj.refresh_from_db()

        self.assertEqual(evento.estado, 'finalizado')
        self.assertEqual(hija_fin.estado, 'finalizada')
        self.assertEqual(hija_canc.estado, 'cancelada')
        self.assertEqual(hija_borr.estado, 'borrador')
        self.assertEqual(hija_recl.estado, 'cancelada')
        self.assertEqual(sol_pend.estado, 'rechazada')
        self.assertEqual(sol_pend.revisado_por_id, self.admin.id)
        self.assertIsNotNone(sol_pend.revisado_at)
        self.assertEqual(sol_aprob.estado, 'aprobada')
        self.assertEqual(hija_curso.estado, 'finalizada')
        self.assertEqual(asist_curso.estado, 'cursando')
        self.assertEqual(hija_taller.estado, 'finalizada')
        self.assertEqual(hija_taller.fecha_fin, fecha_fin_taller)
        self.assertEqual(hija_foro.estado, 'finalizada')
        self.assertEqual(hija_foro.fecha_fin, fecha_fin_taller)

    def test_prefijo_unificado_api_en_rutas_events(self):
        # La ruta antigua sin /api/ ya no debe existir
        res_old = self.client.get('/actividades/')
        self.assertEqual(res_old.status_code, status.HTTP_404_NOT_FOUND)

        # Las nuevas rutas bajo /api/ responden correctamente
        res_act = self.client.get('/api/actividades/')
        res_ev = self.client.get('/api/eventos/')
        self.assertEqual(res_act.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ev.status_code, status.HTTP_200_OK)

@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE03ContratosEventosYConvocatoriaTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='admin.be03@cancun.tecnm.mx', nombre_completo='Admin BE03')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst_admin = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-A03', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_user = Usuario.objects.create_user(email='profe.be03@cancun.tecnm.mx', nombre_completo='Profe Responsable')
        self.profe_user.rol = 'Instructor'
        self.profe_user.save()
        self.profe = Instructor.objects.create(
            usuario=self.profe_user, numero_control='INS-P03', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.otro_profe_user = Usuario.objects.create_user(email='otro.be03@cancun.tecnm.mx', nombre_completo='Otro Profe')
        self.otro_profe_user.rol = 'Instructor'
        self.otro_profe_user.save()
        Instructor.objects.create(
            usuario=self.otro_profe_user, numero_control='INS-O03', procedencia='ITC',
            departamento='Sistemas', especialidad='BD', grado_academico='Licenciatura',
        )

        self.alumno_user = Usuario.objects.create_user(email='al.be03@cancun.tecnm.mx', nombre_completo='Alumno Titular')
        self.alumno_user.rol = 'Alumno'
        self.alumno_user.save()
        Alumno.objects.create(usuario=self.alumno_user, numero_control='21530301', procedencia='ITC')

        self.externo_user = Usuario.objects.create_user(email='ext.be03@empresa.com', nombre_completo='Externo Invitado')
        self.externo_user.rol = 'Externo'
        self.externo_user.save()
        Externo.objects.create(usuario=self.externo_user, tipo_experiencia='Trabajo en el sector', organizacion='Tech')

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_rango_fechas_hija_y_bloqueo_al_acortar_padre_dec_039(self):
        ahora = timezone.now()
        self.autenticar(self.admin)

        res_ev = self.client.post(
            '/api/superadmin/macro-eventos/',
            {
                'titulo': 'Semana Sistemas 2026',
                'lugar': 'Campus ITC',
                'estado': 'borrador',
                'dificultad': 'avanzado',
                'fecha_inicio': (ahora + timedelta(days=5)).isoformat(),
                'fecha_fin': (ahora + timedelta(days=10)).isoformat(),
            },
            format='json',
        )
        self.assertEqual(res_ev.status_code, status.HTTP_201_CREATED)
        ev_id = res_ev.data['macro_evento_id']

        # Hija fuera de rango (inicia antes que el padre) -> 400
        res_bad = self.client.post(
            '/api/superadmin/actividades/',
            {
                'macro_evento_id': ev_id,
                'titulo': 'Foro Temprano',
                'tipo': 'foro',
                'dificultad': 'basico',
                'fecha_inicio': (ahora + timedelta(days=2)).isoformat(),
                'fecha_fin': (ahora + timedelta(days=6)).isoformat(),
                'instructor_respaldo_id': self.profe.id,
            },
            format='json',
        )
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_bad.data['codigo'], 'fecha_hija_fuera_de_rango')

        # Hija dentro de rango con dificultad propia ('basico' aunque padre sea 'avanzado') -> 201
        res_ok = self.client.post(
            '/api/superadmin/actividades/',
            {
                'macro_evento_id': ev_id,
                'titulo': 'Foro Linux',
                'tipo': 'foro',
                'estado': 'borrador',
                'dificultad': 'basico',
                'pin_asistencia': '482910',
                'fecha_inicio': (ahora + timedelta(days=6)).isoformat(),
                'fecha_fin': (ahora + timedelta(days=8)).isoformat(),
                'instructor_respaldo_id': self.profe.id,
                'responsables': [
                    {'usuario_id': self.alumno_user.id, 'tipo_responsabilidad': 'titular'},
                    {'usuario_id': self.profe_user.id, 'tipo_responsabilidad': 'colaborador'},
                ],
            },
            format='json',
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_ok.data['actividad']['tipo'], 'foro')
        self.assertEqual(res_ok.data['actividad']['dificultad'], 'basico')
        self.assertEqual(len(res_ok.data['actividad']['responsables']), 2)

        # Acortar fecha_fin del Evento Padre dejando la hija fuera -> 400
        res_acortar = self.client.patch(
            f'/api/superadmin/macro-eventos/{ev_id}/',
            {'fecha_fin': (ahora + timedelta(days=7)).isoformat()},
            format='json',
        )
        self.assertEqual(res_acortar.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_acortar.data['codigo'], 'fechas_hijas_fuera_de_rango')

    def test_visibilidad_borrador_para_instructor_y_pin_por_rol(self):
        evento = MacroEvento.objects.create(
            titulo='Evento Borrador', lugar='Auditorio', estado='borrador', creado_por=self.admin
        )
        act_borr = Actividad.objects.create(
            macro_evento=evento,
            titulo='Taller Privado Profe',
            tipo='Taller',
            estado='borrador',
            pin_asistencia='991122',
            instructor=self.profe,
            instructor_respaldo=self.profe,
            creado_por=self.admin,
        )
        ActividadResponsable.objects.create(
            actividad=act_borr, usuario=self.profe_user, tipo_responsabilidad='titular', asignado_por=self.admin
        )
        ActividadExpositor.objects.create(
            actividad=act_borr, usuario=self.alumno_user, origen='manual', asignado_por=self.admin
        )

        # Otro instructor puede ver el contenedor en borrador (FR-024), pero NO abrir el borrador ajeno
        self.autenticar(self.otro_profe_user)
        res_ev = self.client.get(f'/api/eventos/{evento.id}/')
        self.assertEqual(res_ev.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ev.data['lugar'], 'Auditorio')
        self.assertEqual(res_ev.data['subeventos'], [])
        res_act_ajena = self.client.get(f'/api/actividades/{act_borr.id}/')
        self.assertEqual(res_act_ajena.status_code, status.HTTP_404_NOT_FOUND)

        # Expositor aprobado SÍ ve la actividad y su pin_asistencia (FR-081)
        self.autenticar(self.alumno_user)
        res_exp = self.client.get(f'/api/actividades/{act_borr.id}/')
        self.assertEqual(res_exp.status_code, status.HTTP_200_OK)
        self.assertEqual(res_exp.data['pin_asistencia'], '991122')

        # Alumno regular en actividad publicada NO recibe pin_asistencia
        act_borr.estado = 'publicada'
        act_borr.save(update_fields=['estado'])
        otro_al = Usuario.objects.create_user(email='reg.be03@cancun.tecnm.mx', nombre_completo='Alumno Regular')
        otro_al.rol = 'Alumno'
        otro_al.save()
        Alumno.objects.create(usuario=otro_al, numero_control='21530399', procedencia='ITC')

        self.autenticar(otro_al)
        res_reg = self.client.get(f'/api/actividades/{act_borr.id}/')
        self.assertEqual(res_reg.status_code, status.HTTP_200_OK)
        self.assertNotIn('pin_asistencia', res_reg.data)

    def test_cupo_10_auto_rechaza_sin_regresar_a_borrador_y_publicar_rechaza_pendientes(self):
        evento = MacroEvento.objects.create(titulo='Convocatoria', estado='reclutando', creado_por=self.admin)
        foro = Actividad.objects.create(
            macro_evento=evento,
            titulo='Foro Cloud',
            tipo='Foro',
            estado='reclutando',
            instructor=self.profe,
            instructor_respaldo=self.profe,
            creado_por=self.admin,
        )
        ActividadResponsable.objects.create(
            actividad=foro, usuario=self.profe_user, tipo_responsabilidad='titular', asignado_por=self.admin
        )

        # Crear 11 postulantes
        solicitudes = []
        for i in range(11):
            u = Usuario.objects.create_user(email=f'exp{i}@cancun.tecnm.mx', nombre_completo=f'Expositor {i}')
            u.rol = 'Alumno'
            u.save()
            Alumno.objects.create(usuario=u, numero_control=f'215310{i:02d}', procedencia='ITC')
            sol = SolicitudExpositor.objects.create(
                actividad=foro,
                usuario=u,
                tema_propuesto=f'Tema {i}',
                objetivo_platica=f'Objetivo {i}',
                estado='pendiente',
            )
            solicitudes.append(sol)

        # El instructor responsable aprueba 10 solicitudes
        self.autenticar(self.profe_user)
        for i in range(10):
            res = self.client.patch(f'/api/solicitudes/{solicitudes[i].id}/revisar/', {'accion': 'aprobar'}, format='json')
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Al cupo #10: la #11 se rechaza automáticamente con notificación y el foro SIGUE en 'reclutando' (DEC-018)
        foro.refresh_from_db()
        solicitudes[10].refresh_from_db()
        self.assertEqual(foro.estado, 'reclutando')
        self.assertEqual(ActividadExpositor.objects.filter(actividad=foro).count(), 10)
        self.assertEqual(solicitudes[10].estado, 'rechazada')
        self.assertTrue(
            Notificacion.objects.filter(usuario=solicitudes[10].usuario, tipo='solicitud_rechazada').exists()
        )

        # Al publicar otra actividad en reclutando, las pendientes restantes se rechazan automáticamente (DEC-017)
        taller = Actividad.objects.create(
            macro_evento=evento,
            titulo='Taller CI/CD',
            tipo='Taller',
            estado='reclutando',
            pin_asistencia='654321',
            instructor=self.profe,
            instructor_respaldo=self.profe,
            creado_por=self.admin,
        )
        sol_pend = SolicitudExpositor.objects.create(
            actividad=taller,
            usuario=self.alumno_user,
            tema_propuesto='GitHub Actions',
            objetivo_platica='Pipelines',
            estado='pendiente',
        )
        self.autenticar(self.admin)
        res_pub = self.client.patch(f'/api/superadmin/actividades/{taller.id}/', {'estado': 'publicado'}, format='json')
        self.assertEqual(res_pub.status_code, status.HTTP_200_OK)
        sol_pend.refresh_from_db()
        self.assertEqual(sol_pend.estado, 'rechazada')

    def test_publicacion_parcial_bloqueo_repostulacion_y_asignacion_manual(self):
        # Evento Padre PUBLICADO + Foro hijo RECLUTANDO (DEC-040)
        evento = MacroEvento.objects.create(titulo='Semana Parcial', estado='publicado', creado_por=self.admin)
        foro = Actividad.objects.create(
            macro_evento=evento,
            titulo='Foro Parcial',
            tipo='Foro',
            estado='reclutando',
            instructor=self.profe,
            instructor_respaldo=self.profe,
            creado_por=self.admin,
        )
        ActividadResponsable.objects.create(
            actividad=foro, usuario=self.profe_user, tipo_responsabilidad='titular', asignado_por=self.admin
        )

        # Externo NO puede postularse abiertamente durante publicación parcial
        self.autenticar(self.externo_user)
        res_ext = self.client.post(
            f'/api/actividades/{foro.id}/postularse/',
            {'tema_propuesto': 'Seguridad', 'objetivo_platica': 'OWASP'},
            format='json',
        )
        self.assertEqual(res_ext.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_ext.data['codigo'], 'publicacion_parcial_solo_alumnos')

        # Alumno SÍ puede postularse
        self.autenticar(self.alumno_user)
        res_al = self.client.post(
            f'/api/actividades/{foro.id}/postularse/',
            {'tema_propuesto': 'Bash', 'objetivo_platica': 'Automatizar'},
            format='json',
        )
        self.assertEqual(res_al.status_code, status.HTTP_201_CREATED)
        sol_id = res_al.data['solicitud']['solicitud_id']

        # Profe rechaza por "error de dedo" -> Alumno NO puede volver a postularse (DEC-031)
        self.autenticar(self.profe_user)
        res_rej = self.client.patch(f'/api/solicitudes/{sol_id}/revisar/', {'accion': 'rechazar'}, format='json')
        self.assertEqual(res_rej.status_code, status.HTTP_200_OK)

        self.autenticar(self.alumno_user)
        res_repost = self.client.post(
            f'/api/actividades/{foro.id}/postularse/',
            {'tema_propuesto': 'Bash 2', 'objetivo_platica': 'Reintento'},
            format='json',
        )
        self.assertEqual(res_repost.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_repost.data['codigo'], 'repostulacion_bloqueada')

        # Profe corrige agregando manualmente al alumno y también puede agregar manualmente al externo (DEC-031, DEC-040)
        self.autenticar(self.profe_user)
        res_man_al = self.client.post(
            f'/api/actividades/{foro.id}/expositores/', {'usuario_id': self.alumno_user.id}, format='json'
        )
        self.assertEqual(res_man_al.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_man_al.data['origen'], 'manual')

        res_man_ext = self.client.post(
            f'/api/actividades/{foro.id}/expositores/', {'usuario_id': self.externo_user.id}, format='json'
        )
        self.assertEqual(res_man_ext.status_code, status.HTTP_201_CREATED)
        self.externo_user.externo.refresh_from_db()
        self.assertEqual(self.externo_user.externo.estado_integracion, 'asignado')


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE04NivelesXPNegativoYFiltroTurnoTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.tz_cancun = ZoneInfo('America/Cancun')
        self.admin = Usuario.objects.create_user(email='adm.be04@cancun.tecnm.mx', nombre_completo='Admin BE04')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-B04', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_user = Usuario.objects.create_user(email='doc.be04@cancun.tecnm.mx', nombre_completo='Docente Bypass')
        self.profe_user.rol = 'Instructor'
        self.profe_user.save()
        Instructor.objects.create(
            usuario=self.profe_user, numero_control='INS-D04', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.externo_user = Usuario.objects.create_user(email='ext.be04@empresa.com', nombre_completo='Externo Bypass')
        self.externo_user.rol = 'Externo'
        self.externo_user.save()
        Externo.objects.create(
            usuario=self.externo_user,
            tipo_experiencia='Trabajo en el sector',
            organizacion='Tech',
            estado_integracion='integrado',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def crear_alumno_con_turno(self, sufijo, turno='no_definido'):
        u = Usuario.objects.create_user(email=f'al.{sufijo}@cancun.tecnm.mx', nombre_completo=f'Alumno {sufijo}')
        u.rol = 'Alumno'
        u.save()
        Alumno.objects.create(usuario=u, numero_control=f'21534{sufijo}', procedencia='ITC', turno=turno)
        return u

    def test_umbrales_xp_incluyendo_negativo_y_elegibilidad_dificultad(self):
        casos = [
            (-195, 'basico', 'Básico', True, 487, True, False, False),
            (0, 'basico', 'Básico', False, 487, True, False, False),
            (486, 'basico', 'Básico', False, 487, True, False, False),
            (487, 'intermedio', 'Intermedio', False, 1201, True, True, False),
            (1200, 'intermedio', 'Intermedio', False, 1201, True, True, False),
            (1201, 'avanzado', 'Avanzado', False, None, True, True, True),
        ]

        evento = MacroEvento.objects.create(
            titulo='Ruta XP', estado='publicado', dificultad='avanzado', creado_por=self.admin
        )
        act_bas = Actividad.objects.create(
            macro_evento=evento, titulo='Curso Basico', tipo='Curso', estado='publicada',
            dificultad='basico', instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        act_int = Actividad.objects.create(
            macro_evento=evento, titulo='Curso Intermedio', tipo='Curso', estado='publicada',
            dificultad='intermedio', instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        act_adv = Actividad.objects.create(
            macro_evento=evento, titulo='Curso Avanzado', tipo='Curso', estado='publicada',
            dificultad='avanzado', instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        for idx, (xp, cod, etiq, es_neg, sig, ok_bas, ok_int, ok_adv) in enumerate(casos):
            al = self.crear_alumno_con_turno(f'xp{idx}', turno='mixto')
            if xp != 0:
                HistorialXP.objects.create(
                    usuario=al, cantidad=xp, tipo='ajuste_admin',
                    clave_idempotencia=f'test-xp-{idx}', creado_por=self.admin,
                )

            resumen = obtener_resumen_nivel_usuario(al)
            self.assertEqual(resumen['xp_total'], xp)
            self.assertEqual(resumen['codigo'], cod)
            self.assertEqual(resumen['etiqueta'], etiq)
            self.assertEqual(resumen['xp_es_negativo'], es_neg)
            self.assertEqual(resumen['xp_siguiente_nivel'], sig)

            self.autenticar(al)
            # Evento Padre avanzado NO bloquea inscripción por dificultad (DEC-029)
            res_ev = self.client.get(f'/api/eventos/{evento.id}/')
            self.assertTrue(res_ev.data['puede_inscribirse'])

            res_bas = self.client.get(f'/api/actividades/{act_bas.id}/').data
            res_int = self.client.get(f'/api/actividades/{act_int.id}/').data
            res_adv = self.client.get(f'/api/actividades/{act_adv.id}/').data

            self.assertEqual(res_bas['puede_inscribirse'], ok_bas)
            self.assertEqual(res_bas['bloqueado_por_dificultad'], not ok_bas)
            self.assertEqual(res_int['puede_inscribirse'], ok_int)
            self.assertEqual(res_int['bloqueado_por_dificultad'], not ok_int)
            self.assertEqual(res_adv['puede_inscribirse'], ok_adv)
            self.assertEqual(res_adv['bloqueado_por_dificultad'], not ok_adv)

    def test_filtrado_catalogo_por_turno_cursos_exentos_y_bypass_instructor_externo(self):
        # Fechas futuras en zona America/Cancun: 09:00 AM y 16:00 PM
        inicio_am = datetime(2027, 1, 15, 9, 0, tzinfo=self.tz_cancun)
        fin_am = datetime(2027, 1, 15, 11, 0, tzinfo=self.tz_cancun)
        inicio_pm = datetime(2027, 1, 15, 16, 0, tzinfo=self.tz_cancun)
        fin_pm = datetime(2027, 1, 15, 18, 0, tzinfo=self.tz_cancun)

        ev_mixto = MacroEvento.objects.create(titulo='Evento Mixto', estado='publicado', creado_por=self.admin)
        ev_solo_pm = MacroEvento.objects.create(titulo='Evento Solo Tarde', estado='publicado', creado_por=self.admin)

        taller_am = Actividad.objects.create(
            macro_evento=ev_mixto, titulo='Taller Matutino', tipo='Taller', estado='publicada',
            dificultad='avanzado', fecha_inicio=inicio_am, fecha_fin=fin_am,
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        foro_pm = Actividad.objects.create(
            macro_evento=ev_solo_pm, titulo='Foro Vespertino', tipo='Foro', estado='publicada',
            dificultad='avanzado', fecha_inicio=inicio_pm, fecha_fin=fin_pm,
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        curso_async = Actividad.objects.create(
            macro_evento=ev_mixto, titulo='Curso Asincrono', tipo='Curso', estado='publicada',
            dificultad='basico', fecha_inicio=inicio_pm,
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        # 1. Alumno AM ve Taller Matutino + Curso Asíncrono (exento de turno), y NO ve Evento Solo Tarde
        al_am = self.crear_alumno_con_turno('am1', turno='am')
        self.autenticar(al_am)
        ids_am = {a['actividad_id'] for a in self.client.get('/api/actividades/').data}
        self.assertEqual(ids_am, {str(taller_am.id), str(curso_async.id)})
        evs_am = {e['macro_evento_id'] for e in self.client.get('/api/eventos/').data}
        self.assertEqual(evs_am, {str(ev_mixto.id)})

        # 2. Alumno PM ve Foro Vespertino + Curso Asíncrono, y ve ambos eventos (ambos tienen >=1 hija visible)
        al_pm = self.crear_alumno_con_turno('pm1', turno='pm')
        self.autenticar(al_pm)
        ids_pm = {a['actividad_id'] for a in self.client.get('/api/actividades/').data}
        self.assertEqual(ids_pm, {str(foro_pm.id), str(curso_async.id)})
        evs_pm = {e['macro_evento_id'] for e in self.client.get('/api/eventos/').data}
        self.assertEqual(evs_pm, {str(ev_mixto.id), str(ev_solo_pm.id)})

        # 3. Alumno Mixto ve todas las actividades
        al_mix = self.crear_alumno_con_turno('mx1', turno='mixto')
        self.autenticar(al_mix)
        ids_mix = {a['actividad_id'] for a in self.client.get('/api/actividades/').data}
        self.assertEqual(ids_mix, {str(taller_am.id), str(foro_pm.id), str(curso_async.id)})

        # 4. Alumno No definido ve todas con etiquetas de turno y mostrar_banner_turno=True
        al_nd = self.crear_alumno_con_turno('nd1', turno='no_definido')
        self.autenticar(al_nd)
        data_nd = self.client.get('/api/actividades/').data
        self.assertEqual(len(data_nd), 3)
        mapa_nd = {a['actividad_id']: a for a in data_nd}
        self.assertEqual(mapa_nd[str(taller_am.id)]['turno_actividad'], 'am')
        self.assertEqual(mapa_nd[str(foro_pm.id)]['turno_actividad'], 'pm')
        self.assertEqual(mapa_nd[str(curso_async.id)]['turno_actividad'], 'todos')
        self.assertTrue(mapa_nd[str(foro_pm.id)]['mostrar_banner_turno'])

        # 5. Instructor y Externo tienen bypass total de turno y dificultad (pueden inscribirse a avanzado con 0 XP)
        for usr in (self.profe_user, self.externo_user):
            self.autenticar(usr)
            data_usr = self.client.get('/api/actividades/').data
            self.assertEqual(len(data_usr), 3)
            mapa_usr = {a['actividad_id']: a for a in data_usr}
            self.assertTrue(mapa_usr[str(taller_am.id)]['puede_inscribirse'])
            self.assertTrue(mapa_usr[str(foro_pm.id)]['puede_inscribirse'])

    def test_bloqueado_por_dificultad_false_cuando_bloqueo_es_por_cupo_fecha_o_estado(self):
        ahora = timezone.now()
        evento = MacroEvento.objects.create(titulo='Evento Bloqueos', estado='publicado', creado_por=self.admin)

        act_llena = Actividad.objects.create(
            macro_evento=evento, titulo='Taller Lleno', tipo='Taller', estado='publicada',
            dificultad='avanzado', cupo_maximo=1,
            fecha_inicio=ahora + timedelta(days=1), fecha_fin=ahora + timedelta(days=2),
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        AsistenciaActividad.objects.create(usuario=self.profe_user, actividad=act_llena, estado='por_asistir')

        act_vencida = Actividad.objects.create(
            macro_evento=evento, titulo='Taller Vencido', tipo='Taller', estado='publicada',
            dificultad='avanzado',
            fecha_inicio=ahora - timedelta(days=3), fecha_fin=ahora - timedelta(days=1),
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        act_recl = Actividad.objects.create(
            macro_evento=evento, titulo='Foro Reclutando', tipo='Foro', estado='reclutando',
            dificultad='avanzado',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        al_basico = self.crear_alumno_con_turno('blq1', turno='mixto')
        self.autenticar(al_basico)

        # Ninguno de estos debe marcar bloqueado_por_dificultad=True (su bloqueo es cupo, fecha o estado)
        for act in (act_llena, act_vencida, act_recl):
            data = self.client.get(f'/api/actividades/{act.id}/').data
            self.assertFalse(data['puede_inscribirse'])
            self.assertFalse(data['bloqueado_por_dificultad'])

        # También aparece en subeventos[] de GET /api/eventos/<uuid>/
        subeventos = self.client.get(f'/api/eventos/{evento.id}/').data['subeventos']
        self.assertTrue(all('bloqueado_por_dificultad' in sub for sub in subeventos))

    def test_actividad_fuera_de_horario_etiqueta_y_visibilidad_por_turno(self):
        inicio_noche = datetime(2027, 1, 15, 23, 0, tzinfo=self.tz_cancun)
        fin_noche = datetime(2027, 1, 15, 23, 55, tzinfo=self.tz_cancun)
        ev = MacroEvento.objects.create(titulo='Evento Nocturno', estado='publicado', creado_por=self.admin)
        taller_noche = Actividad.objects.create(
            macro_evento=ev, titulo='Taller Nocturno', tipo='Taller', estado='publicada',
            dificultad='basico', fecha_inicio=inicio_noche, fecha_fin=fin_noche,
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        # Oculta para alumnos en am, pm y mixto
        for turno_codigo in ('am', 'pm', 'mixto'):
            al = self.crear_alumno_con_turno(f'fh_{turno_codigo}', turno=turno_codigo)
            self.autenticar(al)
            self.assertEqual(self.client.get('/api/actividades/').data, [])
            self.assertEqual(self.client.get('/api/eventos/').data, [])

        # Visible para alumno no_definido con etiqueta limpia
        al_nd = self.crear_alumno_con_turno('fh_nd', turno='no_definido')
        self.autenticar(al_nd)
        data_nd = self.client.get('/api/actividades/').data
        self.assertEqual(len(data_nd), 1)
        self.assertEqual(data_nd[0]['actividad_id'], str(taller_noche.id))
        self.assertEqual(data_nd[0]['turno_actividad'], 'fuera_de_horario')
        self.assertEqual(data_nd[0]['turno_actividad_etiqueta'], 'Fuera de horario escolar')


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE05ExternosEInvitacionesUnSoloUsoTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be05@cancun.tecnm.mx', nombre_completo='Admin BE05')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-B05', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_user = Usuario.objects.create_user(email='prof.be05@cancun.tecnm.mx', nombre_completo='Profe BE05')
        self.profe_user.rol = 'Instructor'
        self.profe_user.save()
        self.profe = Instructor.objects.create(
            usuario=self.profe_user, numero_control='INS-P05', procedencia='ITC',
            departamento='Sistemas', especialidad='Seguridad', grado_academico='Maestría',
        )

        self.ext1_user = Usuario.objects.create_user(email='ext1.be05@empresa.com', nombre_completo='Externo Uno')
        self.ext1_user.rol = 'Externo'
        self.ext1_user.save()
        self.ext1 = Externo.objects.create(
            usuario=self.ext1_user, tipo_experiencia='Trabajo en el sector', organizacion='SecCorp'
        )

        self.ext2_user = Usuario.objects.create_user(email='ext2.be05@empresa.com', nombre_completo='Externo Dos')
        self.ext2_user.rol = 'Externo'
        self.ext2_user.save()
        self.ext2 = Externo.objects.create(
            usuario=self.ext2_user, tipo_experiencia='Trabajo en el sector', organizacion='CloudInc'
        )

        self.alumno_user = Usuario.objects.create_user(email='al.be05@cancun.tecnm.mx', nombre_completo='Alumno BE05')
        self.alumno_user.rol = 'Alumno'
        self.alumno_user.save()
        Alumno.objects.create(usuario=self.alumno_user, numero_control='21530501', procedencia='ITC')

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def crear_foro_en_evento(self, estado_evento='reclutando', estado_foro='reclutando'):
        ev = MacroEvento.objects.create(titulo='Semana Seguridad', estado=estado_evento, creado_por=self.admin)
        foro = Actividad.objects.create(
            macro_evento=ev,
            titulo='Foro Zero Trust',
            tipo='Foro',
            estado=estado_foro,
            instructor=self.profe,
            instructor_respaldo=self.profe,
            creado_por=self.admin,
        )
        ActividadResponsable.objects.create(
            actividad=foro, usuario=self.profe_user, tipo_responsabilidad='titular', asignado_por=self.admin
        )
        return ev, foro

    def test_restriccion_catalogo_externo_en_espera_y_asignado(self):
        ev, foro = self.crear_foro_en_evento(estado_evento='publicado', estado_foro='publicada')
        otra = Actividad.objects.create(
            macro_evento=ev, titulo='Taller Ajeno', tipo='Taller', estado='publicada',
            instructor=self.profe, instructor_respaldo=self.profe, creado_por=self.admin,
        )

        # En espera de asignación -> catálogo vacío y detalle bloqueado
        self.autenticar(self.ext1_user)
        self.assertEqual(self.client.get('/api/actividades/').data, [])
        self.assertEqual(self.client.get('/api/eventos/').data, [])
        self.assertEqual(self.client.get(f'/api/eventos/{ev.id}/').status_code, status.HTTP_403_FORBIDDEN)

        # Asignado a foro -> solo ve foro, no ve Taller Ajeno
        ActividadExpositor.objects.create(actividad=foro, usuario=self.ext1_user, origen='manual', asignado_por=self.admin)
        self.ext1.estado_integracion = 'asignado'
        self.ext1.save(update_fields=['estado_integracion'])

        acts = self.client.get('/api/actividades/').data
        self.assertEqual({a['actividad_id'] for a in acts}, {str(foro.id)})
        self.assertEqual(self.client.get(f'/api/actividades/{otra.id}/').status_code, status.HTTP_404_NOT_FOUND)

    def test_buscador_candidatos_y_rechazo_invitacion_en_curso(self):
        ev = MacroEvento.objects.create(titulo='Semana Cursos', estado='reclutando', creado_por=self.admin)
        curso = Actividad.objects.create(
            macro_evento=ev, titulo='Curso Python', tipo='Curso', estado='borrador',
            instructor=self.profe, instructor_respaldo=self.profe, creado_por=self.admin,
        )
        _, foro = self.crear_foro_en_evento()

        # No responsable -> 403 en buscador
        self.autenticar(self.alumno_user)
        self.assertEqual(
            self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Profe responsable busca externos por texto
        self.autenticar(self.profe_user)
        res_bus = self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?rol=externo&q=Uno')
        self.assertEqual(res_bus.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_bus.data), 1)
        self.assertEqual(res_bus.data[0]['usuario_id'], self.ext1_user.id)

        # Intentar generar invitación en Curso -> 400
        self.autenticar(self.admin)
        res_cur = self.client.post(f'/api/actividades/{curso.id}/invitaciones/', {}, format='json')
        self.assertEqual(res_cur.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_cur.data['codigo'], 'curso_no_admite_invitacion')

    def test_enlace_en_borrador_no_se_consume_y_caduca_al_publicar_padre(self):
        ev, foro = self.crear_foro_en_evento(estado_evento='reclutando', estado_foro='reclutando')

        # Emite enlace válido en reclutando
        self.autenticar(self.profe_user)
        res_crea = self.client.post(f'/api/actividades/{foro.id}/invitaciones/', {}, format='json')
        self.assertEqual(res_crea.status_code, status.HTTP_201_CREATED)
        token = res_crea.data['token']
        inv_id = res_crea.data['invitacion']['invitacion_id']
        self.assertEqual(res_crea.data['ruta_relativa'], f"/#/invitacion-expositor/{token}")

        # El token plano NO está almacenado en PostgreSQL (solo su SHA-256 de 64 chars)
        inv = InvitacionExpositor.objects.get(id=inv_id)
        self.assertNotEqual(inv.token_hash, token)
        self.assertEqual(len(inv.token_hash), 64)

        # Si el Evento Padre vuelve a 'borrador', abrir el enlace responde enlace_no_activo SIN consumir
        ev.estado = 'borrador'
        ev.save(update_fields=['estado'])
        self.autenticar(self.ext1_user)
        res_borr = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_borr.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res_borr.data['codigo'], 'enlace_no_activo')
        inv.refresh_from_db()
        self.assertEqual(inv.estado, 'pendiente')
        self.assertIsNone(inv.usuario_reclamante_id)
        self.assertIsNone(inv.primer_acceso_at)

        # Al publicar el Evento Padre (DEC-040), el enlace caduca automáticamente
        ev.estado = 'reclutando'
        ev.save(update_fields=['estado'])
        self.autenticar(self.admin)
        self.client.patch(f'/api/superadmin/macro-eventos/{ev.id}/', {'estado': 'publicado'}, format='json')

        self.autenticar(self.ext1_user)
        res_cad = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_cad.status_code, status.HTTP_410_GONE)
        self.assertEqual(res_cad.data['codigo'], 'enlace_caducado')

    def test_enlace_un_solo_uso_recarga_mismo_externo_y_bloqueo_tercero(self):
        _, foro = self.crear_foro_en_evento()
        self.autenticar(self.profe_user)
        token = self.client.post(f'/api/actividades/{foro.id}/invitaciones/', {}, format='json').data['token']

        # Primer acceso por Externo 1 -> reclama el enlace y crea notificación de respaldo
        self.autenticar(self.ext1_user)
        res_1 = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_1.status_code, status.HTTP_200_OK)
        self.assertTrue(res_1.data['reclamada_por_mi'])
        self.assertTrue(
            Notificacion.objects.filter(usuario=self.ext1_user, tipo='invitacion_expositor').exists()
        )

        # Recarga de página por el MISMO Externo 1 -> continúa normalmente (DEC-036)
        res_recarga = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_recarga.status_code, status.HTTP_200_OK)
        self.assertTrue(res_recarga.data['valida'])

        # Cualquier otro usuario (Externo 2 o Alumno) -> 403 enlace_un_solo_uso
        self.autenticar(self.ext2_user)
        res_tercero = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_tercero.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_tercero.data['codigo'], 'enlace_un_solo_uso')

        self.autenticar(self.alumno_user)
        res_al = self.client.get(f'/api/invitaciones-expositor/{token}/')
        self.assertEqual(res_al.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_al.data['codigo'], 'enlace_un_solo_uso')

    def test_auto_aprobacion_atomica_y_transicion_a_invitado_integracion_al_finalizar(self):
        _, foro = self.crear_foro_en_evento()
        self.autenticar(self.profe_user)
        token = self.client.post(f'/api/actividades/{foro.id}/invitaciones/', {}, format='json').data['token']

        # Externo 1 envía formulario -> auto-aprobación atómica (DEC-032)
        self.autenticar(self.ext1_user)
        res_ok = self.client.post(
            f'/api/invitaciones-expositor/{token}/aceptar/',
            {
                'tema_propuesto': 'Zero Trust en Linux',
                'objetivo_platica': 'Hardening práctico de servidores',
                'experiencia': '5 años en DevSecOps',
            },
            format='json',
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_ok.data['origen'], 'invitacion')

        exp_reg = ActividadExpositor.objects.get(actividad=foro, usuario=self.ext1_user)
        # Verifica cumplimiento de actividad_expositores_origen_ck
        self.assertEqual(exp_reg.origen, 'invitacion')
        self.assertIsNone(exp_reg.solicitud_id)

        self.ext1.refresh_from_db()
        self.assertEqual(self.ext1.estado_integracion, 'asignado')

        # Al finalizar la actividad -> Externo 1 pasa automáticamente a 'invitado_integracion' (PRD §6.15.3)
        self.autenticar(self.admin)
        res_fin = self.client.patch(f'/api/superadmin/actividades/{foro.id}/', {'estado': 'finalizado'}, format='json')
        self.assertEqual(res_fin.status_code, status.HTTP_200_OK)

        self.ext1.refresh_from_db()
        self.assertEqual(self.ext1.estado_integracion, 'invitado_integracion')
        self.assertTrue(
            Notificacion.objects.filter(usuario=self.ext1_user, tipo='invitacion_integracion').exists()
        )

    def test_revocacion_invitacion_y_respaldo_desde_mis_invitaciones(self):
        _, foro = self.crear_foro_en_evento()
        self.autenticar(self.profe_user)

        # Invitación dirigida a Externo 1 con respaldo en notificaciones/mis-invitaciones
        res_inv = self.client.post(
            f'/api/actividades/{foro.id}/invitaciones/',
            {'usuario_invitado_id': self.ext1_user.id},
            format='json',
        )
        self.assertEqual(res_inv.status_code, status.HTTP_201_CREATED)
        inv_id = res_inv.data['invitacion']['invitacion_id']

        # Externo 1 consulta /api/mis-invitaciones/ y completa por ID sin exponer token en BD
        self.autenticar(self.ext1_user)
        mis_inv = self.client.get('/api/mis-invitaciones/').data
        self.assertEqual(len(mis_inv), 1)
        self.assertEqual(mis_inv[0]['invitacion_id'], inv_id)

        # Externo 2 no puede aceptar por ID (anti-IDOR)
        self.autenticar(self.ext2_user)
        res_idor = self.client.post(
            f'/api/invitaciones-expositor/id/{inv_id}/aceptar/',
            {'tema_propuesto': 'Hack', 'objetivo_platica': 'IDOR'},
            format='json',
        )
        self.assertEqual(res_idor.status_code, status.HTTP_403_FORBIDDEN)

        # Profe revoca una segunda invitación y al abrirla responde 410 enlace_revocado
        self.autenticar(self.profe_user)
        res_inv2 = self.client.post(f'/api/actividades/{foro.id}/invitaciones/', {}, format='json')
        inv2_id = res_inv2.data['invitacion']['invitacion_id']
        tok2 = res_inv2.data['token']

        res_rev = self.client.patch(
            f'/api/invitaciones-expositor/id/{inv2_id}/revocar/',
            {'motivo_revocacion': 'Enlace compartido por error'},
            format='json',
        )
        self.assertEqual(res_rev.status_code, status.HTTP_200_OK)

        self.autenticar(self.ext2_user)
        res_gone = self.client.get(f'/api/invitaciones-expositor/{tok2}/')
        self.assertEqual(res_gone.status_code, status.HTTP_410_GONE)
        self.assertEqual(res_gone.data['codigo'], 'enlace_revocado')

    def test_buscador_candidatos_filtra_en_sql_antes_del_limit_y_valida_limit(self):
        _, foro = self.crear_foro_en_evento()
        # Crea un candidato alfabéticamente al final con nombre en minúsculas para probar icontains y slice
        u_zeta = Usuario.objects.create_user(email='zeta.busqueda@cancun.tecnm.mx', nombre_completo='Zeta Buscable')
        u_zeta.rol = 'Alumno'
        u_zeta.save()
        Alumno.objects.create(usuario=u_zeta, numero_control='21539999', procedencia='ITC')

        self.autenticar(self.profe_user)

        # Con limit=1 y sin ?q=, Zeta no aparece en el primer resultado
        res_lim1 = self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?limit=1')
        self.assertEqual(res_lim1.status_code, status.HTTP_200_OK)
        self.assertIsInstance(res_lim1.data, list)
        self.assertEqual(len(res_lim1.data), 1)
        self.assertNotEqual(res_lim1.data[0]['usuario_id'], u_zeta.id)

        # Con ?q= y espacios/minúsculas + limit=1, el filtro corre en SQL antes del corte y sí encuentra a Zeta
        res_q = self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?q=%20zeta%20&rol=alumno&limit=1')
        self.assertEqual(res_q.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_q.data), 1)
        self.assertEqual(res_q.data[0]['usuario_id'], u_zeta.id)

        # También busca por número de control
        res_nc = self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?q=21539999')
        self.assertEqual(res_nc.status_code, status.HTTP_200_OK)
        self.assertEqual([c['usuario_id'] for c in res_nc.data], [u_zeta.id])

        # Validación de ?limit= inválido -> 400; >100 se acota sin error
        self.assertEqual(
            self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?limit=0').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?limit=abc').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.get(f'/api/actividades/{foro.id}/candidatos-expositor/?limit=500').status_code,
            status.HTTP_200_OK,
        )


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE07FoliosYVerificadorTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be07@cancun.tecnm.mx', nombre_completo='Admin BE07')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-B07', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_user = Usuario.objects.create_user(email='prof.be07@cancun.tecnm.mx', nombre_completo='Profe Verificador')
        self.profe_user.rol = 'Instructor'
        self.profe_user.save()
        Instructor.objects.create(
            usuario=self.profe_user, numero_control='INS-V07', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.alumno_user = Usuario.objects.create_user(email='al.be07@cancun.tecnm.mx', nombre_completo='Alumno Folios')
        self.alumno_user.rol = 'Alumno'
        self.alumno_user.save()
        Alumno.objects.create(usuario=self.alumno_user, numero_control='21530701', procedencia='ITC')

        self.otro_alumno = Usuario.objects.create_user(email='al2.be07@cancun.tecnm.mx', nombre_completo='Otro Alumno')
        self.otro_alumno.rol = 'Alumno'
        self.otro_alumno.save()
        Alumno.objects.create(usuario=self.otro_alumno, numero_control='21530702', procedencia='ITC')

        self.externo_user = Usuario.objects.create_user(email='ext.be07@empresa.com', nombre_completo='Externo Folios')
        self.externo_user.rol = 'Externo'
        self.externo_user.save()
        Externo.objects.create(
            usuario=self.externo_user, tipo_experiencia='Trabajo en el sector',
            organizacion='Tech', estado_integracion='integrado',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_formatos_oficiales_de_folios_y_estabilidad(self):
        ev = MacroEvento.objects.create(titulo='Semana Folios', estado='publicado', creado_por=self.admin)
        contenedor_ind = MacroEvento.objects.create(
            titulo='Actividades Generales UNIX', estado='publicado', creado_por=self.admin
        )
        act_hija = Actividad.objects.create(
            macro_evento=ev, titulo='Taller Docker', tipo='Taller', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        act_ind = Actividad.objects.create(
            macro_evento=contenedor_ind, titulo='Foro Libre', tipo='Foro', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        f_ev, c1 = obtener_o_crear_folio_evento(self.alumno_user, ev)
        f_ev_dup, c2 = obtener_o_crear_folio_evento(self.alumno_user, ev)
        self.assertTrue(c1)
        self.assertFalse(c2)
        self.assertEqual(f_ev.codigo, f_ev_dup.codigo)
        self.assertRegex(f_ev.codigo, rf'^UNIX-EV-21530701-{ev.id.hex[:8].upper()}-\d{{5}}$')

        f_hija, ch1 = obtener_o_crear_folio_actividad(self.alumno_user, act_hija)
        f_hija_dup, ch2 = obtener_o_crear_folio_actividad(self.alumno_user, act_hija)
        self.assertTrue(ch1)
        self.assertFalse(ch2)
        self.assertEqual(f_hija.codigo, f_hija_dup.codigo)
        self.assertRegex(
            f_hija.codigo,
            rf'^UNIX-21530701-{ev.id.hex[:8].upper()}-{act_hija.id.hex[:8].upper()}-[A-Z]{{3}}$',
        )

        f_ind, ci1 = obtener_o_crear_folio_actividad(self.alumno_user, act_ind)
        self.assertTrue(ci1)
        self.assertRegex(
            f_ind.codigo,
            rf'^UNIX-21530701-IND-{act_ind.id.hex[:8].upper()}-[A-Z]{{3}}$',
        )

    def test_revocacion_automatica_al_cancelar_actividad_y_evento(self):
        ev = MacroEvento.objects.create(titulo='Evento Cancelable', estado='publicado', creado_por=self.admin)
        act = Actividad.objects.create(
            macro_evento=ev, titulo='Taller Cancelable', tipo='Taller', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        f_ev, _ = obtener_o_crear_folio_evento(self.alumno_user, ev)
        f_act, _ = obtener_o_crear_folio_actividad(self.alumno_user, act)

        self.autenticar(self.admin)
        res_act = self.client.delete(f'/api/superadmin/actividades/{act.id}/')
        self.assertEqual(res_act.status_code, status.HTTP_200_OK)

        f_act.refresh_from_db()
        self.assertIsNotNone(f_act.revocado_at)
        self.assertIn('cancelada', f_act.motivo_revocacion.lower())

        res_ev = self.client.delete(f'/api/superadmin/macro-eventos/{ev.id}/')
        self.assertEqual(res_ev.status_code, status.HTTP_200_OK)

        f_ev.refresh_from_db()
        self.assertIsNotNone(f_ev.revocado_at)
        self.assertIn('cancelado', f_ev.motivo_revocacion.lower())

    def test_mis_folios_aislamiento_y_derivacion_participando(self):
        ahora = timezone.now()
        ev_iniciado = MacroEvento.objects.create(
            titulo='Evento En Curso',
            estado='publicado',
            fecha_inicio=ahora - timedelta(hours=1),
            fecha_fin=ahora + timedelta(days=2),
            creado_por=self.admin,
        )
        act = Actividad.objects.create(
            macro_evento=ev_iniciado, titulo='Taller Activo', tipo='Taller', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        InscripcionMacro.objects.create(usuario=self.alumno_user, macro_evento=ev_iniciado, estado='reservada')
        AsistenciaActividad.objects.create(usuario=self.alumno_user, actividad=act, estado='asistido')

        f_ev, _ = obtener_o_crear_folio_evento(self.alumno_user, ev_iniciado)
        f_act, _ = obtener_o_crear_folio_actividad(self.alumno_user, act)
        # Folio de otro alumno que NO debe aparecer
        obtener_o_crear_folio_evento(self.otro_alumno, ev_iniciado)

        self.autenticar(self.alumno_user)
        res = self.client.get('/api/mis-folios/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 2)

        por_codigo = {item['codigo']: item for item in res.data}
        self.assertEqual(por_codigo[f_ev.codigo]['estado_actual'], 'participando')
        self.assertTrue(por_codigo[f_ev.codigo]['valido'])
        self.assertEqual(por_codigo[f_act.codigo]['estado_actual'], 'asistido')
        self.assertTrue(por_codigo[f_act.codigo]['valido'])

    def test_verificador_permisos_y_consulta_case_insensitive(self):
        ev = MacroEvento.objects.create(titulo='Evento Verif', estado='publicado', creado_por=self.admin)
        act = Actividad.objects.create(
            macro_evento=ev, titulo='Foro Verif', tipo='Foro', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        AsistenciaActividad.objects.create(usuario=self.alumno_user, actividad=act, estado='por_asistir')
        folio, _ = obtener_o_crear_folio_actividad(self.alumno_user, act)

        # Alumno y Externo bloqueados -> 403
        for usr in (self.alumno_user, self.externo_user):
            self.autenticar(usr)
            res_forb = self.client.get(f'/api/folios/verificar/{folio.codigo}/')
            self.assertEqual(res_forb.status_code, status.HTTP_403_FORBIDDEN)

        # Instructor autorizado consulta en minúsculas -> 200
        self.autenticar(self.profe_user)
        res_ok = self.client.get(f'/api/folios/verificar/{folio.codigo.lower()}/')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data['codigo'], folio.codigo)
        self.assertEqual(res_ok.data['nombre_miembro'], 'Alumno Folios')
        self.assertEqual(res_ok.data['numero_control'], '21530701')
        self.assertEqual(res_ok.data['estado_actual'], 'por_asistir')
        self.assertTrue(res_ok.data['valido'])

        # Código inexistente -> 404
        res_404 = self.client.get('/api/folios/verificar/UNIX-INEXISTENTE-000/')
        self.assertEqual(res_404.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(res_404.data['codigo'], 'folio_no_encontrado')

    def test_dec_037_anonimiza_si_usuario_tiene_asistencia_correccion(self):
        ev = MacroEvento.objects.create(titulo='Ev Corr', estado='publicado', creado_por=self.admin)
        act = Actividad.objects.create(
            macro_evento=ev, titulo='Taller Corr', tipo='Taller', estado='publicada',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        asist = AsistenciaActividad.objects.create(usuario=self.alumno_user, actividad=act, estado='por_asistir')
        AsistenciaCorreccion.objects.create(
            asistencia=asist,
            estado_anterior='por_asistir',
            estado_nuevo='asistido',
            corregido_por=self.profe_user,
            motivo='Confirmación manual',
        )

        # Al intentar eliminar su cuenta, profe_user tiene historial en AsistenciaCorreccion -> anonimización sin IntegrityError
        self.autenticar(self.profe_user)
        res = self.client.delete('/api/auth/perfil/me/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['modo'], 'anonimizacion_irreversible')
        self.profe_user.refresh_from_db()
        self.assertFalse(self.profe_user.is_active)


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE06PortadasInscripcionesYListasTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be06@cancun.tecnm.mx', nombre_completo='Admin BE06')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst_admin = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-A06', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_a_user = Usuario.objects.create_user(email='profea.be06@cancun.tecnm.mx', nombre_completo='Profe A')
        self.profe_a_user.rol = 'Instructor'
        self.profe_a_user.save()
        self.profe_a = Instructor.objects.create(
            usuario=self.profe_a_user, numero_control='INS-PA6', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.profe_b_user = Usuario.objects.create_user(email='profeb.be06@cancun.tecnm.mx', nombre_completo='Profe B')
        self.profe_b_user.rol = 'Instructor'
        self.profe_b_user.save()
        self.profe_b = Instructor.objects.create(
            usuario=self.profe_b_user, numero_control='INS-PB6', procedencia='ITC',
            departamento='Sistemas', especialidad='BD', grado_academico='Maestría',
        )

        self.profe_sin_clases_user = Usuario.objects.create_user(email='profe0.be06@cancun.tecnm.mx', nombre_completo='Profe Sin Clases')
        self.profe_sin_clases_user.rol = 'Instructor'
        self.profe_sin_clases_user.save()
        self.profe_sin_clases = Instructor.objects.create(
            usuario=self.profe_sin_clases_user, numero_control='INS-P06', procedencia='ITC',
            departamento='Sistemas', especialidad='Cloud', grado_academico='Licenciatura',
        )

        self.horario_a = HorarioClase.objects.create(
            instructor=self.profe_a, materia='Redes I', horario='L-M-V 09:00-11:00'
        )
        self.horario_b = HorarioClase.objects.create(
            instructor=self.profe_b, materia='Bases de Datos', horario='M-J 14:00-16:00'
        )

        self.al1_user = Usuario.objects.create_user(email='al1.be06@cancun.tecnm.mx', nombre_completo='Alumno Uno')
        self.al1_user.rol = 'Alumno'
        self.al1_user.save()
        self.al1 = Alumno.objects.create(usuario=self.al1_user, numero_control='21530601', procedencia='ITC', turno='mixto')

        self.al2_user = Usuario.objects.create_user(email='al2.be06@cancun.tecnm.mx', nombre_completo='Alumno Dos')
        self.al2_user.rol = 'Alumno'
        self.al2_user.save()
        self.al2 = Alumno.objects.create(usuario=self.al2_user, numero_control='21530602', procedencia='ITC', turno='mixto')

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_portada_url_validacion_http_https_y_rechazo_esquemas_inseguros(self):
        self.autenticar(self.admin)

        # Rechaza javascript: en MacroEvento
        res_bad = self.client.post(
            '/api/superadmin/macro-eventos/',
            {'titulo': 'Evento XSS', 'portada_url': 'javascript:alert(1)'},
            format='json',
        )
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Acepta https:// en MacroEvento y normaliza "" a None en Actividad
        res_ev = self.client.post(
            '/api/superadmin/macro-eventos/',
            {
                'titulo': 'Semana Portadas',
                'estado': 'publicado',
                'portada_url': 'https://cdn.unixitc.mx/portada-evento.jpg',
            },
            format='json',
        )
        self.assertEqual(res_ev.status_code, status.HTTP_201_CREATED)
        ev_id = res_ev.data['macro_evento_id']

        res_get_ev = self.client.get(f'/api/eventos/{ev_id}/')
        self.assertEqual(res_get_ev.data['portada_url'], 'https://cdn.unixitc.mx/portada-evento.jpg')

        # Rechaza data: en Actividad
        res_bad_act = self.client.post(
            '/api/superadmin/actividades/',
            {
                'macro_evento_id': ev_id,
                'titulo': 'Taller Data',
                'tipo': 'taller',
                'instructor_respaldo_id': self.profe_a.id,
                'portada_url': 'data:image/png;base64,AAAA',
            },
            format='json',
        )
        self.assertEqual(res_bad_act.status_code, status.HTTP_400_BAD_REQUEST)

        # Vacío normaliza a None
        res_act = self.client.post(
            '/api/superadmin/actividades/',
            {
                'macro_evento_id': ev_id,
                'titulo': 'Taller Limpio',
                'tipo': 'taller',
                'instructor_respaldo_id': self.profe_a.id,
                'portada_url': '   ',
            },
            format='json',
        )
        self.assertEqual(res_act.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(res_act.data['actividad']['portada_url'])

    def test_inscripcion_cupo_auto_inscripcion_padre_cancelacion_y_re_reserva_mismo_folio(self):
        # ahora = timezone.now()
        base_dia = timezone.localtime().replace(hour=10, minute=0, second=0, microsecond=0)
        ev = MacroEvento.objects.create(
            titulo='Semana Linux',
            estado='publicado',
            fecha_inicio=base_dia + timedelta(days=1),
            fecha_fin=base_dia + timedelta(days=5),
            creado_por=self.admin,
        )
        taller = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Cupo 1',
            tipo='Taller',
            estado='publicada',
            cupo_maximo=1,
            fecha_inicio=base_dia + timedelta(days=2),
            fecha_fin=base_dia + timedelta(days=2, hours=2),
            instructor=self.profe_sin_clases,
            instructor_respaldo=self.profe_sin_clases,
            creado_por=self.admin,
        )

        # Alumno 1 se inscribe sin estar en el Evento Padre -> auto-inscribe al Padre y emite ambos folios
        self.autenticar(self.al1_user)
        res1 = self.client.post(f'/api/actividades/{taller.id}/inscribirse/', {}, format='json')
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res1.data['auto_inscrito_evento_padre'])
        self.assertIsNotNone(res1.data['folio']['codigo'])
        self.assertIsNotNone(res1.data['folio_evento_padre']['codigo'])
        folio_original = res1.data['folio']['codigo']
        asistencia_id_original = res1.data['asistencia_id']

        # Cupo lleno para Alumno 2 -> 409 cupo_lleno
        self.autenticar(self.al2_user)
        res2 = self.client.post(f'/api/actividades/{taller.id}/inscribirse/', {}, format='json')
        self.assertEqual(res2.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res2.data['codigo'], 'cupo_lleno')

        # Alumno 1 cancela antes de fecha_inicio -> libera cupo, NO revoca folio, mantiene inscripción al Padre
        self.autenticar(self.al1_user)
        res_cancel = self.client.post(f'/api/actividades/{taller.id}/cancelar-inscripcion/')
        self.assertEqual(res_cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(res_cancel.data['estado'], 'cancelada')
        self.assertTrue(res_cancel.data['inscripcion_evento_padre_activa'])

        folio_obj = Folio.objects.get(codigo=folio_original)
        self.assertIsNone(folio_obj.revocado_at)

        # Verifica que inscritos_actuales bajó a 0
        detalle_act = self.client.get(f'/api/actividades/{taller.id}/').data
        self.assertEqual(detalle_act['inscritos_actuales'], 0)
        self.assertFalse(detalle_act['ya_inscrito'])

        # Re-reserva de Alumno 1 reactiva la misma fila (sin DELETE) y conserva el MISMO folio
        res_re = self.client.post(f'/api/actividades/{taller.id}/inscribirse/', {}, format='json')
        self.assertEqual(res_re.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res_re.data['re_reservada'])
        self.assertFalse(res_re.data['auto_inscrito_evento_padre'])
        self.assertEqual(res_re.data['asistencia_id'], asistencia_id_original)
        self.assertEqual(res_re.data['folio']['codigo'], folio_original)
        self.assertEqual(AsistenciaActividad.objects.filter(usuario=self.al1_user, actividad=taller).count(), 1)

    def test_bloqueo_cancelacion_tras_inicio_y_en_curso(self):
        ahora = timezone.now()
        ev = MacroEvento.objects.create(titulo='Ev Cancelaciones', estado='publicado', creado_por=self.admin)
        taller_iniciado = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Ya Iniciado',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=ahora - timedelta(minutes=5),
            fecha_fin=ahora + timedelta(hours=2),
            instructor=self.profe_sin_clases,
            instructor_respaldo=self.profe_sin_clases,
            creado_por=self.admin,
        )
        curso = Actividad.objects.create(
            macro_evento=ev,
            titulo='Curso Bash',
            tipo='Curso',
            estado='publicada',
            instructor=self.profe_sin_clases,
            instructor_respaldo=self.profe_sin_clases,
            creado_por=self.admin,
        )

        self.autenticar(self.al1_user)
        # Inscribe a curso y trata de cancelar -> 400 curso_no_cancelable_por_alumno
        res_cur = self.client.post(f'/api/actividades/{curso.id}/inscribirse/', {}, format='json')
        self.assertEqual(res_cur.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_cur.data['estado'], 'cursando')

        res_cancel_cur = self.client.post(f'/api/actividades/{curso.id}/cancelar-inscripcion/')
        self.assertEqual(res_cancel_cur.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_cancel_cur.data['codigo'], 'curso_no_cancelable_por_alumno')

        # Taller ya iniciado -> 403 cancelacion_bloqueada_tras_inicio
        AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller_iniciado, estado='por_asistir')
        res_cancel_ini = self.client.post(f'/api/actividades/{taller_iniciado.id}/cancelar-inscripcion/')
        self.assertEqual(res_cancel_ini.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_cancel_ini.data['codigo'], 'cancelacion_bloqueada_tras_inicio')

    def test_selector_tres_reglas_cambiar_lista_y_snapshot_al_borrar_horario(self):
        ahora = timezone.now()
        base_dia = timezone.localtime(ahora).replace(hour=10, minute=0, second=0, microsecond=0)
        ev = MacroEvento.objects.create(
            titulo='Semana Listas',
            estado='publicado',
            fecha_inicio=base_dia + timedelta(days=1),
            fecha_fin=base_dia + timedelta(days=5),
            creado_por=self.admin,
        )
        # Vínculo de Alumno 1 con Profe A en Mis clases
        vinculo = VinculoAlumno.objects.create(alumno=self.al1, horario_clase=self.horario_a)

        # Taller 1: Profe A es responsable -> Regla 1 (automatico_mi_clase)
        taller_r1 = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Profe A',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=base_dia + timedelta(days=2),
            fecha_fin=base_dia + timedelta(days=2, hours=2),
            instructor=self.profe_a,
            instructor_respaldo=self.profe_a,
            creado_por=self.admin,
        )
        # Taller 2: Profe B es responsable (Profe A NO) -> Regla 2 (seleccionar_horario)
        taller_r2 = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Profe B',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=base_dia + timedelta(days=3),
            fecha_fin=base_dia + timedelta(days=3, hours=2),
            instructor=self.profe_b,
            instructor_respaldo=self.profe_b,
            creado_por=self.admin,
        )
        # Taller 3: Profe sin clases -> Regla 3 (lista_general_directa)
        taller_r3 = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller General',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=base_dia + timedelta(days=4),
            fecha_fin=base_dia + timedelta(days=4, hours=2),
            instructor=self.profe_sin_clases,
            instructor_respaldo=self.profe_sin_clases,
            creado_por=self.admin,
        )

        self.autenticar(self.al1_user)

        # Verificar opciones-lista para las 3 reglas
        op1 = self.client.get(f'/api/actividades/{taller_r1.id}/opciones-lista/').data
        self.assertEqual(op1['modo'], 'automatico_mi_clase')
        self.assertFalse(op1['requiere_modal'])

        op2 = self.client.get(f'/api/actividades/{taller_r2.id}/opciones-lista/').data
        self.assertEqual(op2['modo'], 'seleccionar_horario')
        self.assertTrue(op2['requiere_modal'])
        self.assertEqual(len(op2['opciones_horario']), 1)
        self.assertIn('Participo por cuenta propia', op2['leyenda'])

        op3 = self.client.get(f'/api/actividades/{taller_r3.id}/opciones-lista/').data
        self.assertEqual(op3['modo'], 'lista_general_directa')
        self.assertFalse(op3['requiere_modal'])

        # Regla 1: inscripción automática con fotografía histórica
        res_r1 = self.client.post(f'/api/actividades/{taller_r1.id}/inscribirse/', {}, format='json')
        self.assertEqual(res_r1.status_code, status.HTTP_201_CREATED)
        self.assertFalse(res_r1.data['por_cuenta_propia'])
        asist_r1 = AsistenciaActividad.objects.get(id=res_r1.data['asistencia_id'])
        self.assertEqual(asist_r1.instructor_lista_id, self.profe_a_user.id)
        self.assertEqual(asist_r1.materia_academica, 'Redes I')

        # Regla 2: rechaza vacío y rechaza horario ajeno (horario_a en Taller de Profe B)
        self.assertEqual(
            self.client.post(f'/api/actividades/{taller_r2.id}/inscribirse/', {}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        res_ajeno = self.client.post(
            f'/api/actividades/{taller_r2.id}/inscribirse/',
            {'horario_lista_id': self.horario_a.id},
            format='json',
        )
        self.assertEqual(res_ajeno.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_ajeno.data['codigo'], 'horario_no_pertenece_a_actividad')

        # Regla 2: inscribe por_cuenta_propia y luego usa "Cambiar horario / lista" a horario_b
        res_r2 = self.client.post(
            f'/api/actividades/{taller_r2.id}/inscribirse/',
            {'por_cuenta_propia': True},
            format='json',
        )
        self.assertEqual(res_r2.status_code, status.HTTP_201_CREATED)
        folio_r2 = res_r2.data['folio']['codigo']

        res_chg = self.client.patch(
            f'/api/actividades/{taller_r2.id}/mi-inscripcion/lista/',
            {'horario_lista_id': self.horario_b.id},
            format='json',
        )
        self.assertEqual(res_chg.status_code, status.HTTP_200_OK)
        self.assertEqual(res_chg.data['folio_codigo'], folio_r2)
        self.assertFalse(res_chg.data['por_cuenta_propia'])

        # Mis clases (accounts_vinculoalumno) sigue intacto con horario_a
        vinculo.refresh_from_db()
        self.assertEqual(vinculo.horario_clase_id, self.horario_a.id)

        # Si taller_r2 ya inició, "Cambiar horario / lista" devuelve 403
        taller_r2.fecha_inicio = ahora - timedelta(minutes=1)
        taller_r2.save(update_fields=['fecha_inicio'])
        res_chg_lock = self.client.patch(
            f'/api/actividades/{taller_r2.id}/mi-inscripcion/lista/',
            {'por_cuenta_propia': True},
            format='json',
        )
        self.assertEqual(res_chg_lock.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_chg_lock.data['codigo'], 'cambio_lista_bloqueado_tras_inicio')

        # Borrar HorarioClase de Profe B deja horario_lista_id=None conservando snapshots de texto
        self.horario_b.delete()
        asist_r2 = AsistenciaActividad.objects.get(usuario=self.al1_user, actividad=taller_r2)
        self.assertIsNone(asist_r2.horario_lista_id)
        self.assertEqual(asist_r2.materia_lista, 'Bases de Datos')
        self.assertEqual(asist_r2.instructor_lista_nombre, 'Profe B')

        # Verificar /api/mis-inscripciones/
        res_mis = self.client.get('/api/mis-inscripciones/')
        self.assertEqual(res_mis.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_mis.data['eventos']), 1)
        self.assertEqual(len(res_mis.data['actividades']), 2)


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE08CheckinPresencialPinGpsTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        cache.clear()
        self.admin = Usuario.objects.create_user(email='adm.be08@cancun.tecnm.mx', nombre_completo='Admin BE08')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-B08', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.al1_user = Usuario.objects.create_user(email='al1.be08@cancun.tecnm.mx', nombre_completo='Alumno Checkin 1')
        self.al1_user.rol = 'Alumno'
        self.al1_user.save()
        Alumno.objects.create(usuario=self.al1_user, numero_control='21530801', procedencia='ITC', turno='mixto')

        self.al2_user = Usuario.objects.create_user(email='al2.be08@cancun.tecnm.mx', nombre_completo='Alumno Checkin 2')
        self.al2_user.rol = 'Alumno'
        self.al2_user.save()
        Alumno.objects.create(usuario=self.al2_user, numero_control='21530802', procedencia='ITC', turno='mixto')

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def crear_taller_presencial(self, fecha_inicio, fecha_fin, pin='482910', radio=50):
        ev = MacroEvento.objects.create(titulo='Semana Checkin', estado='publicado', creado_por=self.admin)
        return Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Checkin',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            lugar='Centro de Cómputo',
            latitud_actividad=21.138700,
            longitud_actividad=-86.835100,
            radio_geocerca_m=radio,
            pin_asistencia=pin,
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )

    def test_pin_numerico_6_digitos_obligatorio_al_publicar_taller_o_foro(self):
        self.autenticar(self.admin)

        # Taller publicado sin PIN -> 400 pin_requerido_para_publicar
        res_sin_pin = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Taller Sin PIN',
                'tipo': 'taller',
                'estado': 'publicado',
                'instructor_respaldo_id': self.inst.id,
            },
            format='json',
        )
        self.assertEqual(res_sin_pin.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_sin_pin.data['codigo'], 'pin_requerido_para_publicar')

        # PIN no numérico o corto -> 400
        for pin_malo in ('abc123', '12345'):
            res_mal = self.client.post(
                '/api/superadmin/actividades/',
                {
                    'titulo': 'Foro Mal PIN',
                    'tipo': 'foro',
                    'estado': 'borrador',
                    'pin_asistencia': pin_malo,
                    'instructor_respaldo_id': self.inst.id,
                },
                format='json',
            )
            self.assertEqual(res_mal.status_code, status.HTTP_400_BAD_REQUEST)

        # Borrador sin PIN sí se crea, pero intentar cambiarlo a publicado sin PIN falla con 400
        res_borr = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Foro Borrador',
                'tipo': 'foro',
                'estado': 'borrador',
                'instructor_respaldo_id': self.inst.id,
            },
            format='json',
        )
        self.assertEqual(res_borr.status_code, status.HTTP_201_CREATED)
        foro_id = res_borr.data['actividad']['actividad_id']

        res_pub_fail = self.client.patch(
            f'/api/superadmin/actividades/{foro_id}/',
            {'estado': 'publicado'},
            format='json',
        )
        self.assertEqual(res_pub_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_pub_fail.data['codigo'], 'pin_requerido_para_publicar')

        # Al mandar PIN de 6 dígitos junto con publicado -> 200 OK
        res_pub_ok = self.client.patch(
            f'/api/superadmin/actividades/{foro_id}/',
            {'estado': 'publicado', 'pin_asistencia': '739104'},
            format='json',
        )
        self.assertEqual(res_pub_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_pub_ok.data['actividad']['pin_asistencia'], '739104')

        # Curso publicado sin PIN sí se permite y fuerza pin_asistencia=None
        res_cur = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Curso Sin PIN',
                'tipo': 'curso',
                'estado': 'publicado',
                'pin_asistencia': '123456',
                'instructor_respaldo_id': self.inst.id,
                'contenido_bloques': [
                    {
                        'titulo': 'Módulo 1',
                        'orden': 1,
                        'temas': [
                            {
                                'titulo': 'Tema 1',
                                'orden': 1,
                                'bloques': [
                                    {'tipo': 'parrafo', 'orden': 1, 'contenido': {'texto': 'Contenido inicial.'}},
                                ],
                            }
                        ],
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(res_cur.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(res_cur.data['actividad']['pin_asistencia'])

    def test_ventana_estricta_15_minutos_antes_durante_y_despues(self):
        ahora = timezone.now()
        taller_futuro = self.crear_taller_presencial(ahora + timedelta(minutes=5), ahora + timedelta(hours=2))
        taller_vencido = self.crear_taller_presencial(ahora - timedelta(minutes=16), ahora + timedelta(hours=2))
        taller_activo = self.crear_taller_presencial(ahora - timedelta(minutes=5), ahora + timedelta(hours=2))

        for act in (taller_futuro, taller_vencido, taller_activo):
            AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=act, estado='por_asistir')

        self.autenticar(self.al1_user)

        # Antes de fecha_inicio -> 403 checkin_no_iniciado
        res_antes = self.client.post(f'/api/actividades/{taller_futuro.id}/checkin/pin/', {'pin': '482910'}, format='json')
        self.assertEqual(res_antes.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_antes.data['codigo'], 'checkin_no_iniciado')

        # Después de 15 min -> 403 ventana_checkin_cerrada
        res_despues = self.client.post(f'/api/actividades/{taller_vencido.id}/checkin/pin/', {'pin': '482910'}, format='json')
        self.assertEqual(res_despues.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_despues.data['codigo'], 'ventana_checkin_cerrada')

        # Dentro de los 15 min -> 200 OK
        res_ok = self.client.post(f'/api/actividades/{taller_activo.id}/checkin/pin/', {'pin': '482910'}, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertTrue(res_ok.data['pin_validado'])
        self.assertEqual(res_ok.data['intentos_gps_restantes'], 3)

    def test_tres_intentos_pin_bloquean_y_contadores_pin_gps_son_separados(self):
        ahora = timezone.now()
        taller = self.crear_taller_presencial(ahora - timedelta(minutes=3), ahora + timedelta(hours=2), pin='482910')
        AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller, estado='por_asistir')
        AsistenciaActividad.objects.create(usuario=self.al2_user, actividad=taller, estado='por_asistir')

        # Alumno 1 falla 3 veces el PIN -> al 4to intento (incluso con PIN real) recibe 403 intentos_pin_agotados
        self.autenticar(self.al1_user)
        for intento in range(1, 4):
            res = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '000000'}, format='json')
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(res.data['intentos_pin'], intento)
            self.assertEqual(res.data['intentos_pin_restantes'], 3 - intento)

        res_blq = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '482910'}, format='json')
        self.assertEqual(res_blq.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_blq.data['codigo'], 'intentos_pin_agotados')

        # Alumno 2 falla 2 veces el PIN y acierta en el 3ro -> conserva sus 3 intentos GPS intactos
        self.autenticar(self.al2_user)
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '111111'}, format='json')
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '222222'}, format='json')
        res_ok = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '482910'}, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertTrue(res_ok.data['pin_validado'])
        self.assertEqual(res_ok.data['intentos_pin'], 2)
        self.assertEqual(res_ok.data['intentos_gps'], 0)
        self.assertEqual(res_ok.data['intentos_gps_restantes'], 3)

    def test_gps_sin_coordenadas_no_descuenta_geocerca_y_flujo_1_mas_2_intentos(self):
        ahora = timezone.now()
        taller = self.crear_taller_presencial(ahora - timedelta(minutes=3), ahora + timedelta(hours=2), pin='482910', radio=50)
        asist1 = AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller, estado='por_asistir')
        asist2 = AsistenciaActividad.objects.create(usuario=self.al2_user, actividad=taller, estado='por_asistir')

        # Alumno 1 intenta GPS antes de validar PIN -> 403 pin_no_validado
        self.autenticar(self.al1_user)
        res_sin_pin = self.client.post(
            f'/api/actividades/{taller.id}/checkin/gps/',
            {'latitud': 21.138700, 'longitud': -86.835100},
            format='json',
        )
        self.assertEqual(res_sin_pin.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_sin_pin.data['codigo'], 'pin_no_validado')

        # Valida PIN primero
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '482910'}, format='json')

        # Payload sin coordenadas / null / fuera de rango -> 400 SIN descontar intentos_gps (DEC-042)
        for bad_payload in ({}, {'latitud': None, 'longitud': -86.83}, {'latitud': 95.0, 'longitud': -86.83}):
            res_bad = self.client.post(f'/api/actividades/{taller.id}/checkin/gps/', bad_payload, format='json')
            self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(res_bad.data['codigo'], 'coordenadas_requeridas')
        asist1.refresh_from_db()
        self.assertEqual(asist1.intentos_gps, 0)

        # 2 intentos fuera de geocerca (~1 km lejos) + 3er intento dentro de radio -> confirma asistencia
        for i in range(1, 3):
            res_far = self.client.post(
                f'/api/actividades/{taller.id}/checkin/gps/',
                {'latitud': 21.148700, 'longitud': -86.835100},
                format='json',
            )
            self.assertEqual(res_far.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(res_far.data['codigo'], 'fuera_de_geocerca')
            self.assertEqual(res_far.data['intentos_gps'], i)
            self.assertEqual(res_far.data['intentos_gps_restantes'], 3 - i)

        res_near = self.client.post(
            f'/api/actividades/{taller.id}/checkin/gps/',
            {'latitud': 21.138720, 'longitud': -86.835110},
            format='json',
        )
        self.assertEqual(res_near.status_code, status.HTTP_200_OK)
        self.assertTrue(res_near.data['asistencia_confirmada'])
        self.assertEqual(res_near.data['estado'], 'asistido')
        self.assertEqual(res_near.data['metodo'], 'check_in')
        self.assertLessEqual(res_near.data['distancia_metros'], 50)

        # Alumno 2 agota 3 intentos GPS fuera de radio -> 4to intento da 403 intentos_gps_agotados
        self.autenticar(self.al2_user)
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '482910'}, format='json')
        for _ in range(3):
            res_out = self.client.post(
                f'/api/actividades/{taller.id}/checkin/gps/',
                {'latitud': 21.148700, 'longitud': -86.835100},
                format='json',
            )
            self.assertEqual(res_out.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(res_out.data['pasa_a_revision_manual'])

        res_agotado = self.client.post(
            f'/api/actividades/{taller.id}/checkin/gps/',
            {'latitud': 21.138700, 'longitud': -86.835100},
            format='json',
        )
        self.assertEqual(res_agotado.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_agotado.data['codigo'], 'intentos_gps_agotados')
        asist2.refresh_from_db()
        self.assertEqual(asist2.estado, 'por_asistir')

    def test_rate_limit_scoped_throttle_en_checkin_pin(self):
        cache.clear()
        ahora = timezone.now()
        taller = self.crear_taller_presencial(
            ahora - timedelta(minutes=2), ahora + timedelta(hours=2), pin='482910'
        )
        AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller, estado='por_asistir')

        self.autenticar(self.al1_user)
        with patch.object(CheckinPinView, 'throttle_classes', [ScopedRateThrottle]), patch.dict(
            ScopedRateThrottle.THROTTLE_RATES, {'checkin_pin': '2/hour'}
        ):
            r1 = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '000000'}, format='json')
            r2 = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '111111'}, format='json')
            r3 = self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '222222'}, format='json')

        self.assertEqual(r1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r3.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE09ListasCorreccionCierre24hYXPTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be09@cancun.tecnm.mx', nombre_completo='Admin BE09')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst_admin = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-A09', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_a_user = Usuario.objects.create_user(email='profea.be09@cancun.tecnm.mx', nombre_completo='Profe Lista A')
        self.profe_a_user.rol = 'Instructor'
        self.profe_a_user.save()
        self.profe_a = Instructor.objects.create(
            usuario=self.profe_a_user, numero_control='INS-PA9', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.profe_b_user = Usuario.objects.create_user(email='profeb.be09@cancun.tecnm.mx', nombre_completo='Profe Lista B')
        self.profe_b_user.rol = 'Instructor'
        self.profe_b_user.save()
        self.profe_b = Instructor.objects.create(
            usuario=self.profe_b_user, numero_control='INS-PB9', procedencia='ITC',
            departamento='Sistemas', especialidad='BD', grado_academico='Maestría',
        )

        self.expositor_user = Usuario.objects.create_user(email='exp.be09@cancun.tecnm.mx', nombre_completo='Expositor BE09')
        self.expositor_user.rol = 'Alumno'
        self.expositor_user.save()
        Alumno.objects.create(usuario=self.expositor_user, numero_control='21530900', procedencia='ITC', turno='mixto')

        self.al1_user = Usuario.objects.create_user(email='al1.be09@cancun.tecnm.mx', nombre_completo='Alumno Uno BE09')
        self.al1_user.rol = 'Alumno'
        self.al1_user.save()
        Alumno.objects.create(usuario=self.al1_user, numero_control='21530901', procedencia='ITC', turno='mixto')

        self.al2_user = Usuario.objects.create_user(email='al2.be09@cancun.tecnm.mx', nombre_completo='Alumno Dos BE09')
        self.al2_user.rol = 'Alumno'
        self.al2_user.save()
        Alumno.objects.create(usuario=self.al2_user, numero_control='21530902', procedencia='ITC', turno='mixto')

        self.al_gen_user = Usuario.objects.create_user(email='algen.be09@cancun.tecnm.mx', nombre_completo='Alumno General BE09')
        self.al_gen_user.rol = 'Alumno'
        self.al_gen_user.save()
        Alumno.objects.create(usuario=self.al_gen_user, numero_control='21530903', procedencia='ITC', turno='mixto')

        self.externo_user = Usuario.objects.create_user(email='ext.be09@empresa.com', nombre_completo='Externo BE09')
        self.externo_user.rol = 'Externo'
        self.externo_user.save()
        Externo.objects.create(
            usuario=self.externo_user,
            tipo_experiencia='Trabajo en el sector',
            organizacion='UnixCorp',
            estado_integracion='integrado',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def crear_taller_con_responsables(self, fecha_inicio, fecha_fin, puntos_xp=50):
        ev = MacroEvento.objects.create(titulo='Semana BE09', estado='publicado', creado_por=self.admin)
        taller = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Seguridad Linux',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            pin_asistencia='556677',
            puntos_xp=puntos_xp,
            instructor=self.profe_a,
            instructor_respaldo=self.profe_a,
            creado_por=self.admin,
        )
        ActividadResponsable.objects.create(
            actividad=taller, usuario=self.profe_a_user, tipo_responsabilidad='titular', asignado_por=self.admin
        )
        ActividadResponsable.objects.create(
            actividad=taller, usuario=self.profe_b_user, tipo_responsabilidad='colaborador', asignado_por=self.admin
        )
        ActividadExpositor.objects.create(
            actividad=taller, usuario=self.expositor_user, origen='manual', asignado_por=self.admin
        )
        return taller

    def test_aislamiento_listas_anti_bola_expositor_minimalista_y_expiracion_24h(self):
        ahora = timezone.now()
        taller = self.crear_taller_con_responsables(ahora - timedelta(hours=4), ahora - timedelta(hours=2))

        asist_a = AsistenciaActividad.objects.create(
            usuario=self.al1_user,
            actividad=taller,
            estado='por_asistir',
            por_cuenta_propia=False,
            instructor_lista=self.profe_a_user,
            instructor_lista_nombre='Profe Lista A',
            materia_lista='Redes I',
            horario_lista_texto='L-M-V 09:00',
        )
        asist_b = AsistenciaActividad.objects.create(
            usuario=self.al2_user,
            actividad=taller,
            estado='por_asistir',
            por_cuenta_propia=False,
            instructor_lista=self.profe_b_user,
            instructor_lista_nombre='Profe Lista B',
            materia_lista='BD I',
            horario_lista_texto='M-J 14:00',
        )
        asist_gen = AsistenciaActividad.objects.create(
            usuario=self.al_gen_user,
            actividad=taller,
            estado='por_asistir',
            por_cuenta_propia=True,
        )

        # 1. Profe B solo ve su propia lista específica + lista general (NO ve la de Profe A)
        self.autenticar(self.profe_b_user)
        res_b = self.client.get(f'/api/actividades/{taller.id}/listas-asistencia/')
        self.assertEqual(res_b.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_b.data['listas_especificas']), 1)
        self.assertEqual(res_b.data['listas_especificas'][0]['instructor_usuario_id'], self.profe_b_user.id)
        self.assertEqual(len(res_b.data['lista_general']), 1)

        # Anti-BOLA: Profe B NO puede corregir la fila de la lista específica de Profe A -> 403
        res_bola = self.client.patch(
            f'/api/asistencias/{asist_a.id}/corregir/',
            {'estado': 'asistido', 'motivo': 'Intento ajeno'},
            format='json',
        )
        self.assertEqual(res_bola.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_bola.data['codigo'], 'lista_de_otro_instructor')

        # 2. Expositor aprobado (dentro de +24 h) ve SOLO lista_general con exactamente 4 campos
        self.autenticar(self.expositor_user)
        res_exp = self.client.get(f'/api/actividades/{taller.id}/listas-asistencia/')
        self.assertEqual(res_exp.status_code, status.HTTP_200_OK)
        self.assertNotIn('listas_especificas', res_exp.data)
        self.assertEqual(len(res_exp.data['lista_general']), 1)
        fila_exp = res_exp.data['lista_general'][0]
        self.assertEqual(set(fila_exp.keys()), {'asistencia_id', 'nombre_completo', 'numero_control', 'estado'})
        self.assertEqual(fila_exp['numero_control'], '21530903')

        # Expositor SÍ ve PIN dentro de +24 h, y NO puede corregir listas específicas
        res_det_ok = self.client.get(f'/api/actividades/{taller.id}/')
        self.assertEqual(res_det_ok.data['pin_asistencia'], '556677')
        res_exp_bad = self.client.patch(
            f'/api/asistencias/{asist_b.id}/corregir/',
            {'estado': 'asistido'},
            format='json',
        )
        self.assertEqual(res_exp_bad.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_exp_bad.data['codigo'], 'expositor_solo_lista_general')

        # Expositor SÍ puede corregir lista general
        res_exp_gen = self.client.patch(
            f'/api/asistencias/{asist_gen.id}/corregir/',
            {'estado': 'asistido', 'motivo': 'Presente en aula'},
            format='json',
        )
        self.assertEqual(res_exp_gen.status_code, status.HTTP_200_OK)

        # 3. Al vencer +24 h: Expositor pierde acceso a listas y al PIN, pero conserva /api/mis-exposiciones/
        taller.fecha_fin = ahora - timedelta(hours=25)
        taller.save(update_fields=['fecha_fin'])

        res_exp_venc = self.client.get(f'/api/actividades/{taller.id}/listas-asistencia/')
        self.assertEqual(res_exp_venc.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_exp_venc.data['codigo'], 'acceso_operativo_expositor_expirado')

        res_det_venc = self.client.get(f'/api/actividades/{taller.id}/')
        self.assertNotIn('pin_asistencia', res_det_venc.data)

        res_mis_exp = self.client.get('/api/mis-exposiciones/')
        self.assertEqual(res_mis_exp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_mis_exp.data), 1)
        self.assertEqual(res_mis_exp.data[0]['actividad_id'], str(taller.id))
        self.assertEqual(res_mis_exp.data[0]['rol'], 'Expositor')
        self.assertTrue(res_mis_exp.data[0]['cuenta_para_cinco_exposiciones'])

    def test_correccion_manual_retiro_exige_motivo_y_preserva_evidencia_checkin(self):
        ahora = timezone.now()
        taller = self.crear_taller_con_responsables(ahora - timedelta(hours=3), ahora - timedelta(hours=1))
        asist = AsistenciaActividad.objects.create(
            usuario=self.al1_user,
            actividad=taller,
            estado='asistido',
            metodo='check_in',
            latitud_alumno=21.138700,
            longitud_alumno=-86.835100,
            distancia_metros=12.5,
            pin_validado_at=ahora - timedelta(hours=2, minutes=55),
            gps_validado_at=ahora - timedelta(hours=2, minutes=54),
            asistio_at=ahora - timedelta(hours=2, minutes=54),
            por_cuenta_propia=False,
            instructor_lista=self.profe_a_user,
            instructor_lista_nombre='Profe Lista A',
        )

        self.autenticar(self.profe_a_user)

        # Retirar asistencia sin motivo -> 400 motivo_obligatorio_para_retiro
        res_sin_motivo = self.client.patch(
            f'/api/asistencias/{asist.id}/corregir/',
            {'estado': 'ausente', 'motivo': '   '},
            format='json',
        )
        self.assertEqual(res_sin_motivo.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_sin_motivo.data['codigo'], 'motivo_obligatorio_para_retiro')

        # Retirar con motivo -> crea fila en AsistenciaCorreccion y PRESERVA metodo='check_in' + GPS/PIN
        res_ok = self.client.patch(
            f'/api/asistencias/{asist.id}/corregir/',
            {'estado': 'ausente', 'motivo': 'Se retiró a los 5 minutos de iniciar'},
            format='json',
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

        asist.refresh_from_db()
        self.assertEqual(asist.estado, 'ausente')
        self.assertEqual(asist.metodo, 'check_in')
        self.assertEqual(asist.distancia_metros, 12.5)
        self.assertIsNotNone(asist.pin_validado_at)
        self.assertIsNotNone(asist.gps_validado_at)
        self.assertEqual(AsistenciaCorreccion.objects.filter(asistencia=asist).count(), 1)

        # Consulta de historial de correcciones
        res_hist = self.client.get(f'/api/asistencias/{asist.id}/correcciones/')
        self.assertEqual(res_hist.status_code, status.HTTP_200_OK)
        self.assertEqual(res_hist.data['metodo_original'], 'check_in')
        self.assertEqual(len(res_hist.data['correcciones']), 1)

    def test_cierre_hibrido_24h_idempotente_xp_penalizacion_notificaciones_y_solo_alumnos(self):
        ahora = timezone.now()
        taller = self.crear_taller_con_responsables(
            ahora - timedelta(hours=30),
            ahora - timedelta(hours=25),
            puntos_xp=60,
        )

        # Alumno 1 asistió -> +60 XP
        AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller, estado='asistido', metodo='check_in')
        # Alumno 2 no llegó (por_asistir) -> pasa a ausente, -195 XP + notificación
        a2 = AsistenciaActividad.objects.create(usuario=self.al2_user, actividad=taller, estado='por_asistir')
        # Alumno general canceló antes -> sin penalización ni XP
        AsistenciaActividad.objects.create(
            usuario=self.al_gen_user, actividad=taller, estado='cancelada', cancelada_at=ahora - timedelta(hours=32)
        )
        # Instructor y Externo en por_asistir -> pasan a ausente, pero NUNCA reciben -195 XP ni notificación
        AsistenciaActividad.objects.create(usuario=self.profe_b_user, actividad=taller, estado='por_asistir')
        AsistenciaActividad.objects.create(usuario=self.externo_user, actividad=taller, estado='por_asistir')

        # Ejecutar comando 2 veces seguidas -> estrictamente idempotente
        call_command('cerrar_asistencias_vencidas')
        call_command('cerrar_asistencias_vencidas')

        taller.refresh_from_db()
        a2.refresh_from_db()
        self.assertIsNotNone(taller.asistencia_cerrada_at)
        self.assertEqual(taller.estado, 'finalizada')
        self.assertEqual(a2.estado, 'ausente')

        # Alumno 1: exactamente 1 registro +60 XP
        self.assertEqual(HistorialXP.objects.filter(usuario=self.al1_user, tipo='asistencia').count(), 1)
        self.assertEqual(HistorialXP.objects.get(usuario=self.al1_user).cantidad, 60)

        # Alumno 2: exactamente 1 penalización -195 XP + 1 notificación y saldo negativo con nivel Básico
        self.assertEqual(HistorialXP.objects.filter(usuario=self.al2_user, tipo='penalizacion_inasistencia').count(), 1)
        self.assertEqual(Notificacion.objects.filter(usuario=self.al2_user, tipo='penalizacion').count(), 1)

        self.autenticar(self.al2_user)
        res_xp = self.client.get('/api/mi-historial-xp/')
        self.assertEqual(res_xp.status_code, status.HTTP_200_OK)
        self.assertEqual(res_xp.data['resumen']['xp_total'], -195)
        self.assertTrue(res_xp.data['resumen']['xp_es_negativo'])
        self.assertEqual(res_xp.data['resumen']['etiqueta'], 'Básico')
        self.assertEqual(len(res_xp.data['movimientos']), 1)

        # Alumno general (canceló), Instructor y Externo -> 0 registros en HistorialXP
        self.assertEqual(HistorialXP.objects.filter(usuario=self.al_gen_user).count(), 0)
        self.assertEqual(HistorialXP.objects.filter(usuario=self.profe_b_user).count(), 0)
        self.assertEqual(HistorialXP.objects.filter(usuario=self.externo_user).count(), 0)

        # Notificaciones: leer una + anti-BOLA + leer-todas
        res_notifs = self.client.get('/api/notificaciones/')
        self.assertEqual(res_notifs.status_code, status.HTTP_200_OK)
        self.assertEqual(res_notifs.data['no_leidas_count'], 1)
        notif_id = res_notifs.data['notificaciones'][0]['notificacion_id']

        # Otro usuario no puede marcar como leída la notificación de al2 (anti-BOLA)
        self.autenticar(self.al1_user)
        self.assertEqual(
            self.client.patch(f'/api/notificaciones/{notif_id}/leer/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Dueño la marca como leída -> no_leidas_count = 0
        self.autenticar(self.al2_user)
        res_leer = self.client.patch(f'/api/notificaciones/{notif_id}/leer/')
        self.assertEqual(res_leer.status_code, status.HTTP_200_OK)
        self.assertTrue(res_leer.data['leida'])
        self.assertEqual(res_leer.data['no_leidas_count'], 0)

        res_todas = self.client.post('/api/notificaciones/leer-todas/')
        self.assertEqual(res_todas.status_code, status.HTTP_200_OK)
        self.assertEqual(res_todas.data['no_leidas_count'], 0)

    def test_bloqueo_cancelacion_tras_cierre_confirmacion_curso_y_reversion_xp(self):
        ahora = timezone.now()
        taller = self.crear_taller_con_responsables(ahora - timedelta(hours=30), ahora - timedelta(hours=25))
        AsistenciaActividad.objects.create(usuario=self.al1_user, actividad=taller, estado='por_asistir')

        # Intentar cancelar Taller ya vencido (>24h): dispara cierre perezoso y bloquea con 409
        self.autenticar(self.admin)
        res_del = self.client.delete(f'/api/superadmin/actividades/{taller.id}/')
        self.assertEqual(res_del.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res_del.data['codigo'], 'actividad_ya_cerrada_con_xp')

        res_patch_cancel = self.client.patch(
            f'/api/superadmin/actividades/{taller.id}/',
            {'estado': 'cancelado'},
            format='json',
        )
        self.assertEqual(res_patch_cancel.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res_patch_cancel.data['codigo'], 'actividad_ya_cerrada_con_xp')

        # Reversión compensatoria auditable de +195 XP por Super Admin (idempotente)
        payload_rev = {
            'usuario_id': self.al1_user.id,
            'cantidad': 195,
            'actividad_id': str(taller.id),
            'motivo': 'Justificante médico aprobado tras cierre',
            'clave_idempotencia': f'rev-med-{taller.id}-{self.al1_user.id}',
        }
        res_rev1 = self.client.post('/api/superadmin/xp/reversion/', payload_rev, format='json')
        self.assertEqual(res_rev1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res_rev1.data['creado'])
        self.assertEqual(res_rev1.data['nivel_actual']['xp_total'], 0)

        # Reintento con la misma clave de idempotencia -> 200 sin duplicar
        res_rev2 = self.client.post('/api/superadmin/xp/reversion/', payload_rev, format='json')
        self.assertEqual(res_rev2.status_code, status.HTTP_200_OK)
        self.assertFalse(res_rev2.data['creado'])
        self.assertEqual(res_rev2.data['nivel_actual']['xp_total'], 0)

        # Cancelar un Curso exige confirmación explícita y motivo (PD-013)
        ev = MacroEvento.objects.create(titulo='Ev Curso', estado='publicado', creado_por=self.admin)
        curso = Actividad.objects.create(
            macro_evento=ev,
            titulo='Curso Cancelable',
            tipo='Curso',
            estado='publicada',
            instructor=self.profe_a,
            instructor_respaldo=self.profe_a,
            creado_por=self.admin,
        )
        res_cur_no = self.client.delete(f'/api/superadmin/actividades/{curso.id}/')
        self.assertEqual(res_cur_no.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(res_cur_no.data['codigo'], 'confirmacion_cancelacion_curso_requerida')

        res_cur_ok = self.client.delete(
            f'/api/superadmin/actividades/{curso.id}/',
            {'confirmar_cancelacion_curso': True, 'motivo_cancelacion': 'Actualización de temario'},
            format='json',
        )
        self.assertEqual(res_cur_ok.status_code, status.HTTP_200_OK)
        curso.refresh_from_db()
        self.assertEqual(curso.estado, 'cancelada')


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BEHotfixOla2RegresionTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.hf2@cancun.tecnm.mx', nombre_completo='Admin Hotfix')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-HF2', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe_user = Usuario.objects.create_user(email='prof.hf2@cancun.tecnm.mx', nombre_completo='Profe Hotfix')
        self.profe_user.rol = 'Instructor'
        self.profe_user.save()
        Instructor.objects.create(
            usuario=self.profe_user, numero_control='INS-PF2', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.al_user = Usuario.objects.create_user(email='al.hf2@cancun.tecnm.mx', nombre_completo='Alumno Hotfix')
        self.al_user.rol = 'Alumno'
        self.al_user.save()
        Alumno.objects.create(usuario=self.al_user, numero_control='21539901', procedencia='ITC', turno='mixto')

        self.al2_user = Usuario.objects.create_user(email='al2.hf2@cancun.tecnm.mx', nombre_completo='Alumno Hotfix 2')
        self.al2_user.rol = 'Alumno'
        self.al2_user.save()
        Alumno.objects.create(usuario=self.al2_user, numero_control='21539902', procedencia='ITC', turno='mixto')

        self.ext_user = Usuario.objects.create_user(email='ext.hf2@empresa.com', nombre_completo='Externo Hotfix')
        self.ext_user.rol = 'Externo'
        self.ext_user.save()
        Externo.objects.create(
            usuario=self.ext_user,
            tipo_experiencia='Trabajo en el sector',
            organizacion='Tech',
            estado_integracion='integrado',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_esquema_espejo_db06_y_get_eventos_200_para_todos_los_roles(self):
        esperado = {
            InscripcionMacro: {
                'id', 'usuario_id', 'macro_evento_id', 'profesor_referencia_id', 'inscrito_at', 'estado'
            },
            MacroEvento: {
                'id', 'titulo', 'descripcion', 'estado', 'fecha_inicio', 'fecha_fin', 'creado_por',
                'created_at', 'updated_at', 'dificultad', 'lugar', 'portada_url'
            },
            Actividad: {
                'id', 'macro_evento_id', 'titulo', 'descripcion', 'tipo', 'estado', 'cupo_maximo',
                'fecha_inicio', 'fecha_fin', 'lugar', 'latitud_actividad', 'longitud_actividad',
                'radio_geocerca_m', 'creado_por', 'created_at', 'updated_at', 'instructor_id',
                'expositor_id', 'puntos_xp', 'pin_asistencia', 'contenido_bloques',
                'expositor_externo_id', 'dificultad', 'instructor_respaldo_id', 'portada_url',
                'asistencia_cerrada_at'
            },
            AsistenciaActividad: {
                'id', 'usuario_id', 'actividad_id', 'metodo', 'latitud_alumno', 'longitud_alumno',
                'distancia_metros', 'registrada_por', 'asistio_at', 'created_at', 'estado',
                'cancelada_at', 'horario_academico_id', 'instructor_academico_id',
                'instructor_academico_nombre', 'materia_academica', 'horario_academico_texto',
                'por_cuenta_propia', 'horario_lista_id', 'instructor_lista_id',
                'instructor_lista_nombre', 'materia_lista', 'horario_lista_texto',
                'intentos_pin', 'pin_validado_at', 'intentos_gps', 'gps_validado_at'
            },
            AsistenciaCorreccion: {
                'id', 'asistencia_id', 'estado_anterior', 'estado_nuevo', 'corregido_por',
                'motivo', 'created_at'
            },
            Folio: {
                'id', 'codigo', 'usuario_id', 'actividad_id', 'tipo_logro', 'emitido_at',
                'emitido_por', 'revocado_at', 'motivo_revocacion', 'macro_evento_id'
            },
            HistorialXP: {
                'id', 'usuario_id', 'cantidad', 'tipo', 'referencia_tipo', 'referencia_id',
                'clave_idempotencia', 'descripcion', 'creado_por', 'created_at'
            },
            Notificacion: {
                'id', 'usuario_id', 'tipo', 'titulo', 'mensaje', 'leida', 'fecha_creacion',
                'actividad_id', 'macro_evento_id', 'clave_idempotencia'
            },
        }
        for modelo, cols_esperadas in esperado.items():
            cols_modelo = {f.column for f in modelo._meta.concrete_fields}
            self.assertEqual(cols_modelo, cols_esperadas, f"Desfase en modelo {modelo.__name__}")

        base_dia = timezone.localtime().replace(hour=10, minute=0, second=0, microsecond=0)
        ev = MacroEvento.objects.create(
            titulo='Semana Esquema',
            estado='publicado',
            fecha_inicio=base_dia + timedelta(days=1),
            fecha_fin=base_dia + timedelta(days=3),
            creado_por=self.admin,
        )
        Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Esquema',
            tipo='Taller',
            estado='publicada',
            pin_asistencia='123456',
            fecha_inicio=base_dia + timedelta(days=1),
            fecha_fin=base_dia + timedelta(days=1, hours=2),
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )
        InscripcionMacro.objects.create(usuario=self.al_user, macro_evento=ev, estado='reservada')

        for usr in (self.al_user, self.profe_user, self.ext_user, self.admin):
            self.autenticar(usr)
            res = self.client.get('/api/eventos/')
            self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_patch_portada_url_persiste_conserva_y_limpia_en_evento_y_actividad(self):
        ev = MacroEvento.objects.create(titulo='Evento Portada Patch', estado='borrador', creado_por=self.admin)
        act = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Portada Patch',
            tipo='Taller',
            estado='borrador',
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )
        url_ev = 'https://cdn.unixitc.mx/evento-v1.png'
        url_act = 'https://cdn.unixitc.mx/taller-v1.png'

        self.autenticar(self.admin)

        # 1) MacroEvento: asignar -> conservar al omitir -> limpiar con null
        r_ev1 = self.client.patch(f'/api/superadmin/macro-eventos/{ev.id}/', {'portada_url': url_ev}, format='json')
        self.assertEqual(r_ev1.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ev1.data['portada_url'], url_ev)
        ev.refresh_from_db()
        self.assertEqual(ev.portada_url, url_ev)
        self.assertEqual(self.client.get(f'/api/superadmin/macro-eventos/{ev.id}/').data['portada_url'], url_ev)

        r_ev2 = self.client.patch(f'/api/superadmin/macro-eventos/{ev.id}/', {'titulo': 'Evento Renombrado'}, format='json')
        self.assertEqual(r_ev2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ev2.data['portada_url'], url_ev)
        ev.refresh_from_db()
        self.assertEqual(ev.portada_url, url_ev)

        r_ev3 = self.client.patch(f'/api/superadmin/macro-eventos/{ev.id}/', {'portada_url': None}, format='json')
        self.assertEqual(r_ev3.status_code, status.HTTP_200_OK)
        self.assertIsNone(r_ev3.data['portada_url'])
        ev.refresh_from_db()
        self.assertIsNone(ev.portada_url)
        self.assertIsNone(self.client.get(f'/api/superadmin/macro-eventos/{ev.id}/').data['portada_url'])

        # 2) Actividad: asignar -> conservar al omitir -> limpiar con null
        r_ac1 = self.client.patch(f'/api/superadmin/actividades/{act.id}/', {'portada_url': url_act}, format='json')
        self.assertEqual(r_ac1.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ac1.data['actividad']['portada_url'], url_act)
        act.refresh_from_db()
        self.assertEqual(act.portada_url, url_act)
        self.assertEqual(self.client.get(f'/api/superadmin/actividades/{act.id}/').data['portada_url'], url_act)

        r_ac2 = self.client.patch(f'/api/superadmin/actividades/{act.id}/', {'titulo': 'Taller Renombrado'}, format='json')
        self.assertEqual(r_ac2.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ac2.data['actividad']['portada_url'], url_act)
        act.refresh_from_db()
        self.assertEqual(act.portada_url, url_act)

        r_ac3 = self.client.patch(f'/api/superadmin/actividades/{act.id}/', {'portada_url': None}, format='json')
        self.assertEqual(r_ac3.status_code, status.HTTP_200_OK)
        self.assertIsNone(r_ac3.data['actividad']['portada_url'])
        act.refresh_from_db()
        self.assertIsNone(act.portada_url)
        self.assertIsNone(self.client.get(f'/api/superadmin/actividades/{act.id}/').data['portada_url'])

    def test_checkin_estado_progresion_completa_y_casos_limite(self):
        ahora = timezone.now()
        ev = MacroEvento.objects.create(titulo='Evento Checkin Estado', estado='publicado', creado_por=self.admin)
        taller = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Reanudable',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=ahora - timedelta(minutes=3),
            fecha_fin=ahora + timedelta(hours=2),
            lugar='Centro de Cómputo',
            latitud_actividad=21.138700,
            longitud_actividad=-86.835100,
            radio_geocerca_m=50,
            pin_asistencia='314159',
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )
        curso = Actividad.objects.create(
            macro_evento=ev,
            titulo='Curso Sin Checkin',
            tipo='Curso',
            estado='publicada',
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )

        # Sin inscripción -> checkin_estado es None en detalle
        self.autenticar(self.al_user)
        self.assertIsNone(self.client.get(f'/api/actividades/{taller.id}/').data['checkin_estado'])

        # Curso inscrito -> checkin_estado es None en ambos endpoints
        AsistenciaActividad.objects.create(usuario=self.al_user, actividad=curso, estado='cursando')
        self.assertIsNone(self.client.get(f'/api/actividades/{curso.id}/').data['checkin_estado'])

        # Taller inscrito -> progresión completa en detalle y mis-inscripciones
        AsistenciaActividad.objects.create(usuario=self.al_user, actividad=taller, estado='por_asistir')

        def obtener_estados():
            det = self.client.get(f'/api/actividades/{taller.id}/').data['checkin_estado']
            mis = self.client.get('/api/mis-inscripciones/').data['actividades']
            item_taller = next(a for a in mis if a['actividad_id'] == str(taller.id))
            item_curso = next(a for a in mis if a['actividad_id'] == str(curso.id))
            self.assertIsNone(item_curso['checkin_estado'])
            return det, item_taller['checkin_estado']

        # Paso 0: inicial en ventana
        det0, mis0 = obtener_estados()
        for est in (det0, mis0):
            self.assertFalse(est['pin_validado'])
            self.assertEqual(est['intentos_pin_usados'], 0)
            self.assertEqual(est['intentos_pin_restantes'], 3)
            self.assertTrue(est['ventana_checkin_abierta'])
            self.assertFalse(est['pasa_a_revision_manual'])
            self.assertEqual(est['siguiente_paso'], 'pin')

        # Paso 1: 1 PIN erróneo
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '000000'}, format='json')
        det1, mis1 = obtener_estados()
        for est in (det1, mis1):
            self.assertEqual(est['intentos_pin_usados'], 1)
            self.assertEqual(est['intentos_pin_restantes'], 2)
            self.assertEqual(est['siguiente_paso'], 'pin')

        # Paso 2: PIN correcto -> siguiente_paso='gps'
        self.client.post(f'/api/actividades/{taller.id}/checkin/pin/', {'pin': '314159'}, format='json')
        det2, mis2 = obtener_estados()
        for est in (det2, mis2):
            self.assertTrue(est['pin_validado'])
            self.assertIsNotNone(est['pin_validado_at'])
            self.assertEqual(est['intentos_gps_restantes'], 3)
            self.assertEqual(est['siguiente_paso'], 'gps')

        # Paso 3: 1 GPS fuera de geocerca
        self.client.post(
            f'/api/actividades/{taller.id}/checkin/gps/',
            {'latitud': 21.148700, 'longitud': -86.835100},
            format='json',
        )
        det3, mis3 = obtener_estados()
        for est in (det3, mis3):
            self.assertEqual(est['intentos_gps_usados'], 1)
            self.assertEqual(est['intentos_gps_restantes'], 2)
            self.assertIsNotNone(est['distancia_metros'])
            self.assertEqual(est['siguiente_paso'], 'gps')

        # Paso 4: GPS válido -> asistencia_confirmada=True, siguiente_paso='confirmado'
        self.client.post(
            f'/api/actividades/{taller.id}/checkin/gps/',
            {'latitud': 21.138710, 'longitud': -86.835110},
            format='json',
        )
        det4, mis4 = obtener_estados()
        for est in (det4, mis4):
            self.assertTrue(est['asistencia_confirmada'])
            self.assertTrue(est['gps_validado'])
            self.assertIsNotNone(est['gps_validado_at'])
            self.assertEqual(est['siguiente_paso'], 'confirmado')

        # Caso límite A: 3 intentos PIN agotados -> pasa_a_revision_manual=True, siguiente_paso='revision_manual'
        AsistenciaActividad.objects.create(
            usuario=self.al2_user, actividad=taller, estado='por_asistir', intentos_pin=3
        )
        self.autenticar(self.al2_user)
        det_ag = self.client.get(f'/api/actividades/{taller.id}/').data['checkin_estado']
        self.assertTrue(det_ag['pasa_a_revision_manual'])
        self.assertEqual(det_ag['siguiente_paso'], 'revision_manual')

        # Caso límite B: ventana de 15 min vencida -> pasa_a_revision_manual=True, siguiente_paso='revision_manual'
        taller_venc = Actividad.objects.create(
            macro_evento=ev,
            titulo='Taller Ventana Vencida',
            tipo='Taller',
            estado='publicada',
            fecha_inicio=ahora - timedelta(minutes=20),
            fecha_fin=ahora + timedelta(hours=1),
            pin_asistencia='314159',
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
        )
        AsistenciaActividad.objects.create(usuario=self.al2_user, actividad=taller_venc, estado='por_asistir')
        det_venc = self.client.get(f'/api/actividades/{taller_venc.id}/').data['checkin_estado']
        self.assertFalse(det_venc['ventana_checkin_abierta'])
        self.assertTrue(det_venc['pasa_a_revision_manual'])
        self.assertEqual(det_venc['siguiente_paso'], 'revision_manual')


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE11AFolioCincoExposicionesTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be11a@cancun.tecnm.mx', nombre_completo='Admin BE11A')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        Instructor.objects.create(
            usuario=self.admin, numero_control='INS-11A', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.profe = Usuario.objects.create_user(email='prof.be11a@cancun.tecnm.mx', nombre_completo='Profe BE11A')
        self.profe.rol = 'Instructor'
        self.profe.save()
        Instructor.objects.create(
            usuario=self.profe, numero_control='INS-11B', procedencia='ITC',
            departamento='Sistemas', especialidad='Redes', grado_academico='Maestría',
        )

        self.alumno = Usuario.objects.create_user(email='al.be11a@cancun.tecnm.mx', nombre_completo='Alumno Expositor 5x')
        self.alumno.rol = 'Alumno'
        self.alumno.save()
        Alumno.objects.create(usuario=self.alumno, numero_control='21531101', procedencia='ITC', turno='mixto')

        self.externo = Usuario.objects.create_user(email='ext.be11a@empresa.com', nombre_completo='Externo BE11A')
        self.externo.rol = 'Externo'
        self.externo.save()
        Externo.objects.create(
            usuario=self.externo, tipo_experiencia='Trabajo en el sector',
            organizacion='UnixLab', estado_integracion='integrado',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_formato_idempotencia_restriccion_rol_y_lectura_en_mis_folios_y_verificador(self):
        # Rechaza Instructor y Externo
        with self.assertRaises(ValueError):
            obtener_o_crear_folio_cinco_exposiciones(self.profe)
        with self.assertRaises(ValueError):
            obtener_o_crear_folio_cinco_exposiciones(self.externo)

        # Emisión e idempotencia para Alumno
        folio1, creado1 = obtener_o_crear_folio_cinco_exposiciones(self.alumno, emitido_por=self.admin)
        folio2, creado2 = obtener_o_crear_folio_cinco_exposiciones(self.alumno, emitido_por=self.admin)
        self.assertTrue(creado1)
        self.assertFalse(creado2)
        self.assertEqual(folio1.id, folio2.id)
        self.assertEqual(folio1.codigo, folio2.codigo)
        self.assertIsNone(folio1.actividad_id)
        self.assertIsNone(folio1.macro_evento_id)
        self.assertEqual(folio1.tipo_logro, 'cinco_exposiciones')
        self.assertRegex(folio1.codigo, r'^UNIX-EXP5-21531101-\d{5}$')

        # Lectura limpia en /api/mis-folios/
        self.autenticar(self.alumno)
        res_mis = self.client.get('/api/mis-folios/')
        self.assertEqual(res_mis.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_mis.data), 1)
        item = res_mis.data[0]
        self.assertEqual(item['codigo'], folio1.codigo)
        self.assertEqual(item['tipo_folio'], 'cinco_exposiciones')
        self.assertEqual(item['estado_actual'], 'vigente')
        self.assertTrue(item['valido'])
        self.assertIsNone(item['evento_titulo'])
        self.assertIsNone(item['actividad_titulo'])

        # Lectura limpia en /api/folios/verificar/<codigo>/
        self.autenticar(self.profe)
        res_ver = self.client.get(f'/api/folios/verificar/{folio1.codigo}/')
        self.assertEqual(res_ver.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ver.data['tipo_folio'], 'cinco_exposiciones')
        self.assertEqual(res_ver.data['estado_actual'], 'vigente')
        self.assertTrue(res_ver.data['valido'])
        self.assertEqual(res_ver.data['nombre_miembro'], 'Alumno Expositor 5x')
        self.assertEqual(res_ver.data['numero_control'], '21531101')

        # Si el folio es revocado -> estado_actual='revocado' y valido=False
        folio1.revocado_at = timezone.now()
        folio1.motivo_revocacion = 'Corrección administrativa de conteo'
        folio1.save(update_fields=['revocado_at', 'motivo_revocacion'])

        res_rev = self.client.get(f'/api/folios/verificar/{folio1.codigo}/')
        self.assertEqual(res_rev.status_code, status.HTTP_200_OK)
        self.assertEqual(res_rev.data['estado_actual'], 'revocado')
        self.assertFalse(res_rev.data['valido'])


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE12RecordatoriosProgramadosTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be12@cancun.tecnm.mx', nombre_completo='Admin BE12')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-12A', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

        self.al_asist = Usuario.objects.create_user(email='asist.be12@cancun.tecnm.mx', nombre_completo='Alumno Asistente')
        self.al_asist.rol = 'Alumno'
        self.al_asist.save()
        Alumno.objects.create(usuario=self.al_asist, numero_control='21531201', procedencia='ITC', turno='mixto')

        self.al_exp = Usuario.objects.create_user(email='exp.be12@cancun.tecnm.mx', nombre_completo='Alumno Expositor')
        self.al_exp.rol = 'Alumno'
        self.al_exp.save()
        Alumno.objects.create(usuario=self.al_exp, numero_control='21531202', procedencia='ITC', turno='mixto')

        self.al_cancel = Usuario.objects.create_user(email='canc.be12@cancun.tecnm.mx', nombre_completo='Alumno Cancelado')
        self.al_cancel.rol = 'Alumno'
        self.al_cancel.save()
        Alumno.objects.create(usuario=self.al_cancel, numero_control='21531203', procedencia='ITC', turno='mixto')

        self.al_ambos = Usuario.objects.create_user(email='ambos.be12@cancun.tecnm.mx', nombre_completo='Alumno Doble Rol')
        self.al_ambos.rol = 'Alumno'
        self.al_ambos.save()
        Alumno.objects.create(usuario=self.al_ambos, numero_control='21531204', procedencia='ITC', turno='mixto')

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def test_recordatorio_evento_24h_ventana_y_exclusiones(self):
        ahora = timezone.now()
        ev_ok = MacroEvento.objects.create(
            titulo='Semana UNIX 12h', estado='publicado',
            fecha_inicio=ahora + timedelta(hours=12), fecha_fin=ahora + timedelta(days=2),
            lugar='Auditorio ITC', creado_por=self.admin,
        )
        ev_lejos = MacroEvento.objects.create(
            titulo='Semana Lejana 30h', estado='publicado',
            fecha_inicio=ahora + timedelta(hours=30), fecha_fin=ahora + timedelta(days=3),
            creado_por=self.admin,
        )
        ev_pasado = MacroEvento.objects.create(
            titulo='Semana Iniciada', estado='publicado',
            fecha_inicio=ahora - timedelta(minutes=10), fecha_fin=ahora + timedelta(days=1),
            creado_por=self.admin,
        )
        ev_recl = MacroEvento.objects.create(
            titulo='Semana Reclutando', estado='reclutando',
            fecha_inicio=ahora + timedelta(hours=10), fecha_fin=ahora + timedelta(days=2),
            creado_por=self.admin,
        )
        ev_canc = MacroEvento.objects.create(
            titulo='Semana Cancelada', estado='cancelado',
            fecha_inicio=ahora + timedelta(hours=10), fecha_fin=ahora + timedelta(days=2),
            creado_por=self.admin,
        )
        ev_contenedor = MacroEvento.objects.create(
            titulo='Actividades Generales UNIX', estado='publicado',
            fecha_inicio=ahora + timedelta(hours=6), creado_por=self.admin,
        )

        for ev in (ev_ok, ev_lejos, ev_pasado, ev_recl, ev_canc, ev_contenedor):
            InscripcionMacro.objects.create(usuario=self.al_asist, macro_evento=ev, estado='reservada')
        InscripcionMacro.objects.create(usuario=self.al_cancel, macro_evento=ev_ok, estado='cancelada')

        call_command('enviar_recordatorios_pendientes')

        notifs_ok = Notificacion.objects.filter(usuario=self.al_asist, tipo='recordatorio_evento')
        self.assertEqual(notifs_ok.count(), 1)
        self.assertEqual(notifs_ok.first().macro_evento_id, ev_ok.id)
        self.assertIsNone(notifs_ok.first().actividad_id)
        self.assertEqual(Notificacion.objects.filter(usuario=self.al_cancel).count(), 0)

    def test_recordatorio_taller_foro_1h_audiencia_unificada_y_cero_duplicados(self):
        ahora = timezone.now()
        ev_pub = MacroEvento.objects.create(
            titulo='Congreso Activo', estado='publicado',
            fecha_inicio=ahora + timedelta(hours=30), fecha_fin=ahora + timedelta(days=3),
            creado_por=self.admin,
        )
        ev_canc = MacroEvento.objects.create(
            titulo='Congreso Cancelado', estado='cancelado',
            fecha_inicio=ahora + timedelta(minutes=40), creado_por=self.admin,
        )

        taller_ok = Actividad.objects.create(
            macro_evento=ev_pub, titulo='Taller Kernel', tipo='Taller', estado='publicada',
            fecha_inicio=ahora + timedelta(minutes=40), fecha_fin=ahora + timedelta(hours=2),
            lugar='Centro de Cómputo', pin_asistencia='112233',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        foro_ok = Actividad.objects.create(
            macro_evento=ev_pub, titulo='Foro Open Source', tipo='Foro', estado='publicada',
            fecha_inicio=ahora + timedelta(minutes=30), fecha_fin=ahora + timedelta(hours=2),
            lugar='Auditorio', pin_asistencia='445566',
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        curso_excl = Actividad.objects.create(
            macro_evento=ev_pub, titulo='Curso Git', tipo='Curso', estado='publicada',
            fecha_inicio=ahora + timedelta(minutes=30),
            instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )
        taller_padre_canc = Actividad.objects.create(
            macro_evento=ev_canc, titulo='Taller Hijo Cancelado', tipo='Taller', estado='publicada',
            fecha_inicio=ahora + timedelta(minutes=30), fecha_fin=ahora + timedelta(hours=2),
            pin_asistencia='998877', instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
        )

        # Taller: asistente activo, expositor aprobado, inscripción cancelada y usuario con doble rol
        AsistenciaActividad.objects.create(usuario=self.al_asist, actividad=taller_ok, estado='por_asistir')
        ActividadExpositor.objects.create(actividad=taller_ok, usuario=self.al_exp, origen='manual', asignado_por=self.admin)
        AsistenciaActividad.objects.create(usuario=self.al_cancel, actividad=taller_ok, estado='cancelada', cancelada_at=ahora)
        AsistenciaActividad.objects.create(usuario=self.al_ambos, actividad=taller_ok, estado='por_asistir')
        ActividadExpositor.objects.create(actividad=taller_ok, usuario=self.al_ambos, origen='manual', asignado_por=self.admin)

        # Foro + Curso + Taller de padre cancelado
        AsistenciaActividad.objects.create(usuario=self.al_asist, actividad=foro_ok, estado='por_asistir')
        AsistenciaActividad.objects.create(usuario=self.al_asist, actividad=curso_excl, estado='cursando')
        AsistenciaActividad.objects.create(usuario=self.al_asist, actividad=taller_padre_canc, estado='por_asistir')

        # Ejecutar 2 veces seguidas el comando + disparos perezosos en endpoints -> CERO duplicados
        call_command('enviar_recordatorios_pendientes')
        call_command('enviar_recordatorios_pendientes')

        self.autenticar(self.al_asist)
        res_notifs = self.client.get('/api/notificaciones/')
        self.assertEqual(res_notifs.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/mis-inscripciones/').status_code, status.HTTP_200_OK)

        # al_asist recibe exactamente 2 avisos: 1 recordatorio_taller y 1 recordatorio_foro (ni Curso ni padre cancelado)
        tipos_asist = list(
            Notificacion.objects.filter(usuario=self.al_asist).values_list('tipo', flat=True).order_by('tipo')
        )
        self.assertEqual(tipos_asist, ['recordatorio_foro', 'recordatorio_taller'])

        # al_exp recibe 1 aviso de taller con contexto de expositor
        notifs_exp = Notificacion.objects.filter(usuario=self.al_exp)
        self.assertEqual(notifs_exp.count(), 1)
        self.assertEqual(notifs_exp.first().tipo, 'recordatorio_taller')
        self.assertIn('expositor', notifs_exp.first().mensaje.lower())

        # al_ambos recibe 1 único aviso deduplicado con prioridad al contexto de expositor
        notifs_ambos = Notificacion.objects.filter(usuario=self.al_ambos)
        self.assertEqual(notifs_ambos.count(), 1)
        self.assertIn('expositor', notifs_ambos.first().mensaje.lower())

        # al_cancel no recibe nada
        self.assertEqual(Notificacion.objects.filter(usuario=self.al_cancel).count(), 0)

    def test_disparo_perezoso_crea_recordatorio_al_consultar_notificaciones_sin_cron(self):
        ahora = timezone.now()
        ev = MacroEvento.objects.create(
            titulo='Evento Perezoso 5h', estado='publicado',
            fecha_inicio=ahora + timedelta(hours=5), fecha_fin=ahora + timedelta(days=1),
            creado_por=self.admin,
        )
        InscripcionMacro.objects.create(usuario=self.al_asist, macro_evento=ev, estado='reservada')

        # Sin correr el comando, GET /api/notificaciones/ dispara la creación idempotente
        self.autenticar(self.al_asist)
        r1 = self.client.get('/api/notificaciones/')
        r2 = self.client.get('/api/notificaciones/')
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data['no_leidas_count'], 1)
        self.assertEqual(r1.data['notificaciones'][0]['tipo'], 'recordatorio_evento')
        self.assertEqual(r2.data['no_leidas_count'], 1)
        self.assertEqual(Notificacion.objects.filter(usuario=self.al_asist).count(), 1)


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class BE10ACursosSchemaYValidacionTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()

    def setUp(self):
        self.admin = Usuario.objects.create_user(email='adm.be10a@cancun.tecnm.mx', nombre_completo='Admin BE10A')
        self.admin.rol = 'Instructor'
        self.admin.is_superuser = True
        self.admin.save()
        self.inst = Instructor.objects.create(
            usuario=self.admin, numero_control='INS-10A', procedencia='ITC',
            departamento='Sistemas', especialidad='UNIX', grado_academico='Maestría',
        )

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')

    def _contenido_completo_7_bloques(self):
        return [
            {
                "titulo": "Módulo 1: Fundamentos UNIX",
                "orden": 1,
                "temas": [
                    {
                        "titulo": "Tema 1.1: Terminal y Recursos",
                        "orden": 1,
                        "bloques": [
                            {"tipo": "titulo", "orden": 1, "contenido": {"texto": "Introducción", "nivel": 2}},
                            {"tipo": "parrafo", "orden": 2, "contenido": {"texto": "Usa `ls -la` para **listar** archivos *ocultos*."}},
                            {"tipo": "lista", "orden": 3, "contenido": {"estilo": "vinetas", "items": ["**Primer** paso", "Usa `cd`"]}},
                            {"tipo": "imagen", "orden": 4, "contenido": {"url": "https://cdn.unixitc.mx/diagrama.png", "pie": "Árbol UNIX"}},
                            {"tipo": "video", "orden": 5, "contenido": {"url": "https://youtu.be/dQw4w9WgXcQ"}},
                        ],
                        "subtemas": [
                            {
                                "titulo": "Subtema 1.1.1: Documentación y Enlaces",
                                "orden": 1,
                                "bloques": [
                                    {
                                        "tipo": "documento",
                                        "orden": 1,
                                        "contenido": {
                                            "url": "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWx/view?usp=sharing",
                                            "titulo": "Guía PDF",
                                        },
                                    },
                                    {
                                        "tipo": "enlace_externo",
                                        "orden": 2,
                                        "contenido": {"url": "https://man7.org/linux/man-pages/", "etiqueta": "Man Pages"},
                                    },
                                ],
                            }
                        ],
                    }
                ],
            }
        ]

    def test_curso_jerarquia_7_bloques_normaliza_uuids_youtube_drive_y_mapa_bloques(self):
        self.autenticar(self.admin)
        res = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Curso Linux Completo',
                'tipo': 'curso',
                'estado': 'publicado',
                'instructor_respaldo_id': self.inst.id,
                'contenido_bloques': self._contenido_completo_7_bloques(),
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        contenido = res.data['actividad']['contenido_bloques']

        mod = contenido[0]
        tema = mod['temas'][0]
        subtema = tema['subtemas'][0]

        # UUIDs generados automáticamente y defaults de obligatorio
        self.assertTrue(len(mod['id']) == 36)
        self.assertFalse(tema['bloques'][0]['obligatorio'])  # titulo -> default False
        self.assertTrue(tema['bloques'][1]['obligatorio'])   # parrafo -> default True

        # Video normalizado a embed_url y video_id
        video_blq = tema['bloques'][4]['contenido']
        self.assertEqual(video_blq['video_id'], 'dQw4w9WgXcQ')
        self.assertEqual(video_blq['embed_url'], 'https://www.youtube.com/embed/dQw4w9WgXcQ')

        # Documento Drive normalizado a /preview
        doc_blq = subtema['bloques'][0]['contenido']
        self.assertEqual(
            doc_blq['url'],
            'https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWx/preview',
        )

        # Helper extraer_mapa_bloques_curso cubre los 7 bloques (5 directos + 2 en subtema)
        mapa = extraer_mapa_bloques_curso(contenido)
        self.assertEqual(len(mapa), 7)
        self.assertIsNone(mapa[tema['bloques'][0]['id']]['subtema_id'])
        self.assertEqual(mapa[subtema['bloques'][0]['id']]['subtema_id'], subtema['id'])

    def test_rechazos_de_seguridad_html_markdown_enlaces_youtube_drive_y_publicacion_vacia(self):
        self.autenticar(self.admin)

        def crear_curso_con_bloque(bloque, estado='borrador'):
            return self.client.post(
                '/api/superadmin/actividades/',
                {
                    'titulo': 'Curso Validacion',
                    'tipo': 'curso',
                    'estado': estado,
                    'instructor_respaldo_id': self.inst.id,
                    'contenido_bloques': [
                        {'titulo': 'M1', 'temas': [{'titulo': 'T1', 'bloques': [bloque]}]}
                    ],
                },
                format='json',
            )

        # 1. HTML prohibido (<script>, <img>, <a>)
        for html_mal in ('<script>alert(1)</script>', '<img src=x onerror=alert(1)>', '<a href="https://evil.com">click</a>'):
            r = crear_curso_con_bloque({'tipo': 'parrafo', 'contenido': {'texto': html_mal}})
            self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(r.data['codigo'], 'html_no_permitido')

        # 2. Enlace o imagen en Markdown dentro de parrafo o lista
        r_md_link = crear_curso_con_bloque({'tipo': 'parrafo', 'contenido': {'texto': 'Visita [aquí](https://example.com)'}})
        self.assertEqual(r_md_link.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_md_link.data['codigo'], 'markdown_enlace_no_permitido')

        r_md_img = crear_curso_con_bloque({'tipo': 'lista', 'contenido': {'estilo': 'vinetas', 'items': ['![foto](https://x.com/a.png)']}})
        self.assertEqual(r_md_img.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_md_img.data['codigo'], 'markdown_enlace_no_permitido')

        # 3. Google Drive rechazado en bloque video
        r_vid = crear_curso_con_bloque({
            'tipo': 'video',
            'contenido': {'url': 'https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWx/view'},
        })
        self.assertEqual(r_vid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_vid.data['codigo'], 'video_solo_youtube')

        # 4. Host no-Drive rechazado en bloque documento
        r_doc = crear_curso_con_bloque({
            'tipo': 'documento',
            'contenido': {'url': 'https://dropbox.com/s/archivo.pdf'},
        })
        self.assertEqual(r_doc.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_doc.data['codigo'], 'documento_solo_google_drive')

        # 5. Esquema javascript: rechazado en enlace_externo
        r_js = crear_curso_con_bloque({
            'tipo': 'enlace_externo',
            'contenido': {'url': 'javascript:alert(1)', 'etiqueta': 'Click'},
        })
        self.assertEqual(r_js.status_code, status.HTTP_400_BAD_REQUEST)

        # 6. Publicar curso vacío o con solo bloque no obligatorio (titulo) -> 400 curso_sin_contenido_publicable
        r_vacio = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Curso Vacio',
                'tipo': 'curso',
                'estado': 'publicado',
                'instructor_respaldo_id': self.inst.id,
                'contenido_bloques': [],
            },
            format='json',
        )
        self.assertEqual(r_vacio.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_vacio.data['codigo'], 'curso_sin_contenido_publicable')

        r_solo_tit = crear_curso_con_bloque(
            {'tipo': 'titulo', 'contenido': {'texto': 'Solo título', 'nivel': 2}},
            estado='publicado',
        )
        self.assertEqual(r_solo_tit.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_solo_tit.data['codigo'], 'curso_sin_contenido_publicable')

        # 7. Borrador vacío sí se permite, pero PATCH a publicado sin agregar contenido falla con 400
        r_borr = self.client.post(
            '/api/superadmin/actividades/',
            {
                'titulo': 'Curso Borrador Vacio',
                'tipo': 'curso',
                'estado': 'borrador',
                'instructor_respaldo_id': self.inst.id,
            },
            format='json',
        )
        self.assertEqual(r_borr.status_code, status.HTTP_201_CREATED)
        cid = r_borr.data['actividad']['actividad_id']
        r_pub_fail = self.client.patch(f'/api/superadmin/actividades/{cid}/', {'estado': 'publicado'}, format='json')
        self.assertEqual(r_pub_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_pub_fail.data['codigo'], 'curso_sin_contenido_publicable')

    def test_finalizar_evento_padre_penaliza_alumnos_en_curso_hijo_inconcluso_e_idempotencia(self):
        ahora = timezone.now()
        ev = MacroEvento.objects.create(
            titulo='Semana Cursos Hijos',
            estado='publicado',
            fecha_inicio=ahora - timedelta(days=5),
            fecha_fin=ahora - timedelta(hours=1),
            creado_por=self.admin,
        )
        curso_hijo = Actividad.objects.create(
            macro_evento=ev,
            titulo='Curso Bash Hijo',
            tipo='Curso',
            estado='publicada',
            puntos_xp=80,
            instructor=self.inst,
            instructor_respaldo=self.inst,
            creado_por=self.admin,
            contenido_bloques=self._contenido_completo_7_bloques(),
        )

        # Perfiles de prueba
        al_por_asistir = Usuario.objects.create_user(email='pa.be10a@cancun.tecnm.mx', nombre_completo='Al Por Asistir')
        al_por_asistir.rol = 'Alumno'; al_por_asistir.save()
        Alumno.objects.create(usuario=al_por_asistir, numero_control='21531011', procedencia='ITC')

        al_cursando = Usuario.objects.create_user(email='cur.be10a@cancun.tecnm.mx', nombre_completo='Al Cursando')
        al_cursando.rol = 'Alumno'; al_cursando.save()
        Alumno.objects.create(usuario=al_cursando, numero_control='21531012', procedencia='ITC')

        al_terminado = Usuario.objects.create_user(email='ter.be10a@cancun.tecnm.mx', nombre_completo='Al Terminado')
        al_terminado.rol = 'Alumno'; al_terminado.save()
        Alumno.objects.create(usuario=al_terminado, numero_control='21531013', procedencia='ITC')

        al_cancelada = Usuario.objects.create_user(email='can.be10a@cancun.tecnm.mx', nombre_completo='Al Cancelada')
        al_cancelada.rol = 'Alumno'; al_cancelada.save()
        Alumno.objects.create(usuario=al_cancelada, numero_control='21531014', procedencia='ITC')

        profe_cur = Usuario.objects.create_user(email='prof.be10a@cancun.tecnm.mx', nombre_completo='Profe Cursando')
        profe_cur.rol = 'Instructor'; profe_cur.save()
        Instructor.objects.create(
            usuario=profe_cur, numero_control='INS-10P', procedencia='ITC',
            departamento='Sistemas', especialidad='Linux', grado_academico='Maestría',
        )

        ext_cur = Usuario.objects.create_user(email='ext.be10a@empresa.com', nombre_completo='Externo Cursando')
        ext_cur.rol = 'Externo'; ext_cur.save()
        Externo.objects.create(
            usuario=ext_cur, tipo_experiencia='Trabajo en el sector',
            organizacion='Tech', estado_integracion='integrado',
        )

        AsistenciaActividad.objects.create(usuario=al_por_asistir, actividad=curso_hijo, estado='por_asistir')
        AsistenciaActividad.objects.create(usuario=al_cursando, actividad=curso_hijo, estado='cursando')
        AsistenciaActividad.objects.create(usuario=al_terminado, actividad=curso_hijo, estado='terminado')
        AsistenciaActividad.objects.create(usuario=al_cancelada, actividad=curso_hijo, estado='cancelada', cancelada_at=ahora)
        AsistenciaActividad.objects.create(usuario=profe_cur, actividad=curso_hijo, estado='cursando')
        AsistenciaActividad.objects.create(usuario=ext_cur, actividad=curso_hijo, estado='cursando')

        self.autenticar(self.admin)
        res = self.client.patch(
            f'/api/superadmin/macro-eventos/{ev.id}/',
            {'estado': 'finalizado', 'confirmar_cierre_activas': True},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data['resumen_cierre']['cursos_finalizados'], 1)
        self.assertEqual(res.data['resumen_cierre']['cursos_inconclusos_penalizados'], 2)

        curso_hijo.refresh_from_db()
        self.assertEqual(curso_hijo.estado, 'finalizada')
        # Se conservan intactas las 6 filas históricas en asistencias_actividad
        self.assertEqual(AsistenciaActividad.objects.filter(actividad=curso_hijo).count(), 6)

        # Penalización -195 XP + notificación solo a al_por_asistir y al_cursando
        for usr in (al_por_asistir, al_cursando):
            pen = HistorialXP.objects.filter(usuario=usr, tipo='penalizacion_curso_incompleto')
            self.assertEqual(pen.count(), 1)
            self.assertEqual(pen.first().cantidad, -195)
            self.assertEqual(pen.first().referencia_id, curso_hijo.id)
            self.assertEqual(Notificacion.objects.filter(usuario=usr, tipo='penalizacion', actividad=curso_hijo).count(), 1)

        # Cero penalización a terminado, cancelada, Instructor y Externo
        for usr in (al_terminado, al_cancelada, profe_cur, ext_cur):
            self.assertEqual(HistorialXP.objects.filter(usuario=usr).count(), 0)
            self.assertEqual(Notificacion.objects.filter(usuario=usr, tipo='penalizacion').count(), 0)

        # Re-invocar el servicio de cierre es estrictamente idempotente (0 duplicados)
        from .servicios_cierre import penalizar_cursos_hijos_inconclusos
        res_dup = penalizar_cursos_hijos_inconclusos([curso_hijo], ev)
        self.assertEqual(res_dup['penalizaciones_aplicadas'], 0)
        self.assertEqual(res_dup['notificaciones_enviadas'], 0)

    def test_cancelacion_excepcional_curso_preserva_terminados_y_soporta_anulacion_administrativa(self):
        ev = MacroEvento.objects.create(titulo='Ev Cancel Curso', estado='publicado', creado_por=self.admin)

        al_ter = Usuario.objects.create_user(email='terc.be10a@cancun.tecnm.mx', nombre_completo='Alumno Terminado')
        al_ter.rol = 'Alumno'; al_ter.save()
        Alumno.objects.create(usuario=al_ter, numero_control='21531021', procedencia='ITC')

        al_inc = Usuario.objects.create_user(email='incc.be10a@cancun.tecnm.mx', nombre_completo='Alumno Cursando')
        al_inc.rol = 'Alumno'; al_inc.save()
        Alumno.objects.create(usuario=al_inc, numero_control='21531022', procedencia='ITC')

        # Caso A: Cancelación normal de curso -> 0 penalización, revoca inconcluso, preserva folio y XP de terminado
        curso_a = Actividad.objects.create(
            macro_evento=ev, titulo='Curso Cancelacion Normal', tipo='Curso', estado='publicada',
            puntos_xp=100, instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
            contenido_bloques=self._contenido_completo_7_bloques(),
        )
        AsistenciaActividad.objects.create(usuario=al_ter, actividad=curso_a, estado='terminado')
        AsistenciaActividad.objects.create(usuario=al_inc, actividad=curso_a, estado='cursando')
        folio_ter_a, _ = obtener_o_crear_folio_actividad(al_ter, curso_a)
        folio_inc_a, _ = obtener_o_crear_folio_actividad(al_inc, curso_a)
        HistorialXP.objects.create(
            usuario=al_ter, cantidad=100, tipo='curso_completado',
            referencia_tipo='actividad', referencia_id=curso_a.id,
            clave_idempotencia=f'test-cc-{curso_a.id}-{al_ter.id}', descripcion='Curso completado',
        )

        self.autenticar(self.admin)
        res_a = self.client.delete(
            f'/api/superadmin/actividades/{curso_a.id}/',
            {'confirmar_cancelacion_curso': True, 'motivo_cancelacion': 'Cambio de plan de estudios'},
            format='json',
        )
        self.assertEqual(res_a.status_code, status.HTTP_200_OK, res_a.data)
        self.assertEqual(res_a.data['resumen_cancelacion_curso']['terminados_preservados'], 1)
        self.assertEqual(res_a.data['resumen_cancelacion_curso']['folios_revocados'], 1)

        folio_ter_a.refresh_from_db()
        folio_inc_a.refresh_from_db()
        self.assertIsNone(folio_ter_a.revocado_at)
        self.assertIsNotNone(folio_inc_a.revocado_at)
        # Cero penalización -195 XP al alumno en cursando, y el alumno terminado conserva sus +100 XP
        self.assertEqual(HistorialXP.objects.filter(usuario=al_inc).count(), 0)
        self.assertEqual(HistorialXP.objects.filter(usuario=al_ter, tipo='reversion').count(), 0)

        # Caso B: Cancelación con anular_por_error_administrativo=True -> revoca también terminado, revierte XP y notifica
        curso_b = Actividad.objects.create(
            macro_evento=ev, titulo='Curso Anulacion Error', tipo='Curso', estado='publicada',
            puntos_xp=120, instructor=self.inst, instructor_respaldo=self.inst, creado_por=self.admin,
            contenido_bloques=self._contenido_completo_7_bloques(),
        )
        AsistenciaActividad.objects.create(usuario=al_ter, actividad=curso_b, estado='terminado')
        AsistenciaActividad.objects.create(usuario=al_inc, actividad=curso_b, estado='cursando')
        folio_ter_b, _ = obtener_o_crear_folio_actividad(al_ter, curso_b)
        folio_inc_b, _ = obtener_o_crear_folio_actividad(al_inc, curso_b)
        HistorialXP.objects.create(
            usuario=al_ter, cantidad=120, tipo='curso_completado',
            referencia_tipo='actividad', referencia_id=curso_b.id,
            clave_idempotencia=f'test-cc-{curso_b.id}-{al_ter.id}', descripcion='Curso completado B',
        )

        res_b = self.client.patch(
            f'/api/superadmin/actividades/{curso_b.id}/',
            {
                'estado': 'cancelado',
                'confirmar_cancelacion_curso': True,
                'motivo_cancelacion': 'Curso duplicado por error operativo',
                'anular_por_error_administrativo': True,
            },
            format='json',
        )
        self.assertEqual(res_b.status_code, status.HTTP_200_OK, res_b.data)
        self.assertEqual(res_b.data['resumen_cancelacion_curso']['folios_revocados'], 2)
        self.assertEqual(res_b.data['resumen_cancelacion_curso']['reversiones_xp_aplicadas'], 1)
        self.assertEqual(res_b.data['resumen_cancelacion_curso']['notificaciones_anulacion'], 1)

        folio_ter_b.refresh_from_db()
        folio_inc_b.refresh_from_db()
        self.assertIsNotNone(folio_ter_b.revocado_at)
        self.assertIsNotNone(folio_inc_b.revocado_at)

        rev = HistorialXP.objects.get(usuario=al_ter, tipo='reversion', referencia_id=curso_b.id)
        self.assertEqual(rev.cantidad, -120)
        self.assertEqual(Notificacion.objects.filter(usuario=al_ter, tipo='anulacion_curso', actividad=curso_b).count(), 1)
        self.assertEqual(HistorialXP.objects.filter(usuario=al_inc).count(), 0)