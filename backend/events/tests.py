from django.conf import settings
from django.db import connection
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta
from django.utils import timezone

from accounts.models import Instructor, Usuario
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