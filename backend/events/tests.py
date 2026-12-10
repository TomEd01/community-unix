from django.conf import settings
from django.db import connection
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Instructor, Usuario
from .models import (
    Actividad,
    AsistenciaActividad,
    Folio,
    HistorialXP,
    InscripcionMacro,
    MacroEvento,
    SolicitudExpositor,
)

REST_SIN_THROTTLE = {
    **settings.REST_FRAMEWORK,
    'DEFAULT_THROTTLE_CLASSES': [],
}

MODELOS_NO_GESTIONADOS = [
    MacroEvento,
    Actividad,
    InscripcionMacro,
    SolicitudExpositor,
    AsistenciaActividad,
    HistorialXP,
    Folio,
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

        res = self.client.delete(f'/superadmin/macro-eventos/{evento.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['estado'], 'cancelado')

        evento.refresh_from_db()
        self.assertEqual(evento.estado, 'cancelado')

        # Intentar cancelar de nuevo o editar un cancelado queda bloqueado
        res_dup = self.client.delete(f'/superadmin/macro-eventos/{evento.id}/')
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

        res = self.client.delete(f'/superadmin/actividades/{act.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['estado'], 'cancelado')

        act.refresh_from_db()
        self.assertEqual(act.estado, 'cancelada')

    def test_finalizar_macro_evento_no_sobrescribe_estados_de_hijas(self):
        evento = MacroEvento.objects.create(titulo='Semana UNIX', estado='publicado', creado_por=self.admin)
        curso_activo = Actividad.objects.create(
            macro_evento=evento,
            titulo='Curso Linux',
            tipo='Curso',
            estado='publicada',
            creado_por=self.admin,
        )
        taller_borrador = Actividad.objects.create(
            macro_evento=evento,
            titulo='Taller Pendiente',
            tipo='Taller',
            estado='borrador',
            creado_por=self.admin,
        )

        res = self.client.patch(
            f'/superadmin/macro-eventos/{evento.id}/',
            {'estado': 'finalizado'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        evento.refresh_from_db()
        curso_activo.refresh_from_db()
        taller_borrador.refresh_from_db()

        self.assertEqual(evento.estado, 'finalizado')
        # Cada actividad hija conserva su estado propio sin cierre masivo
        self.assertEqual(curso_activo.estado, 'publicada')
        self.assertEqual(taller_borrador.estado, 'borrador')