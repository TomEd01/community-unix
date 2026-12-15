from unittest.mock import patch

from django.conf import settings
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Alumno, Externo, HorarioClase, Instructor, Usuario, VinculoAlumno
from events.tests import asegurar_tablas_events_en_memoria
from events.models import Actividad, AsistenciaActividad, HistorialXP, InscripcionMacro, MacroEvento

REST_SIN_THROTTLE = {
    **settings.REST_FRAMEWORK,
    'DEFAULT_THROTTLE_CLASSES': [],
}

NIVEL_MOCK = {
    'codigo': 'basico',
    'etiqueta': 'Básico',
    'xp_total': 0,
    'xp_siguiente_nivel': 487,
    'mostrar_barra_xp': True,
    'bypass_dificultad': False,
}


@override_settings(REST_FRAMEWORK=REST_SIN_THROTTLE)
class AccountsBaseTestCase(APITestCase):
    @classmethod
    def setUpClass(cls):
        asegurar_tablas_events_en_memoria()
        super().setUpClass()
    
    def setUp(self):
        patcher = patch('accounts.views.obtener_resumen_nivel_usuario', return_value=NIVEL_MOCK)
        self.mock_nivel = patcher.start()
        self.addCleanup(patcher.stop)

    def autenticar(self, user):
        refresh = RefreshToken.for_user(user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}')
        return refresh

    def crear_alumno(self, email='alumno@cancun.tecnm.mx', nombre='Alumno Prueba', num_control='21530001'):
        user = Usuario.objects.create_user(email=email, nombre_completo=nombre)
        user.rol = 'Alumno'
        user.save()
        alumno = Alumno.objects.create(usuario=user, numero_control=num_control, procedencia='ITC')
        return user, alumno

    def crear_instructor(self, email='profe@cancun.tecnm.mx', nombre='Profe Prueba', num_control='INS-001'):
        user = Usuario.objects.create_user(email=email, nombre_completo=nombre)
        user.rol = 'Instructor'
        user.save()
        inst = Instructor.objects.create(
            usuario=user,
            numero_control=num_control,
            procedencia='ITC',
            departamento='Sistemas',
            especialidad='Redes',
            grado_academico='Maestría',
        )
        return user, inst

    def crear_externo(self, email='externo@empresa.com', nombre='Externo Prueba'):
        user = Usuario.objects.create_user(email=email, nombre_completo=nombre)
        user.rol = 'Externo'
        user.save()
        ext = Externo.objects.create(
            usuario=user,
            tipo_experiencia='Trabajo en el sector',
            organizacion='Empresa Tech',
        )
        return user, ext


class AutenticacionYTokenTests(AccountsBaseTestCase):
    @patch('accounts.views.id_token.verify_oauth2_token')
    def test_google_login_crea_usuario_nuevo_y_devuelve_tokens(self, mock_verify):
        mock_verify.return_value = {
            'email': 'nuevo@cancun.tecnm.mx',
            'name': 'Usuario Nuevo',
        }

        res = self.client.post('/api/auth/google/', {'id_token': 'token-valido', 'rol': 'Alumno'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['Nuevo'])
        self.assertIn('token', res.data)
        self.assertIn('refresh', res.data)
        self.assertGreater(res.data['expira_en_segundos'], 0)
        self.assertTrue(Usuario.objects.filter(email='nuevo@cancun.tecnm.mx').exists())

    @patch('accounts.views.id_token.verify_oauth2_token')
    def test_google_login_usuario_con_perfil_no_pide_onboarding(self, mock_verify):
        user, _ = self.crear_alumno()
        mock_verify.return_value = {'email': user.email, 'name': user.nombre_completo}

        res = self.client.post('/api/auth/google/', {'id_token': 'token-valido'}, format='json')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['Nuevo'])

    @patch('accounts.views.id_token.verify_oauth2_token', side_effect=ValueError('Invalid'))
    def test_google_login_rechaza_token_invalido(self, _mock_verify):
        res = self.client.post('/api/auth/google/', {'id_token': 'token-roto'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_renovar_token_exitoso_y_token_invalido(self):
        user, _ = self.crear_alumno()
        refresh = RefreshToken.for_user(user)

        res_ok = self.client.post('/api/auth/token/refresh/', {'refresh': str(refresh)}, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertIn('token', res_ok.data)
        self.assertIn('refresh', res_ok.data)

        res_bad = self.client.post('/api/auth/token/refresh/', {'refresh': 'invalido'}, format='json')
        self.assertEqual(res_bad.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_bad.data['codigo'], 'sesion_expirada')


class PerfilYOnboardingTests(AccountsBaseTestCase):
    def test_completar_perfil_alumno_exitoso_y_bloqueo_sin_matricula(self):
        user = Usuario.objects.create_user(email='onb@cancun.tecnm.mx', nombre_completo='Sin Perfil')
        self.autenticar(user)

        res_sin_id = self.client.post(
            '/api/auth/completar_perfil/',
            {'rol': 'alumno', 'procedencia': 'ITC'},
            format='json',
        )
        self.assertEqual(res_sin_id.status_code, status.HTTP_400_BAD_REQUEST)

        res_ok = self.client.post(
            '/api/auth/completar_perfil/',
            {
                'rol': 'alumno',
                'nombre_completo': 'Alumno Completo',
                'numero_control': ' 21530099 ',
                'procedencia': 'Otra institución',
                'nombre_institucion': 'TecNM Mérida',
            },
            format='json',
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        alumno = Alumno.objects.get(usuario=user)
        self.assertEqual(alumno.numero_control, '21530099')
        self.assertEqual(alumno.procedencia, 'TecNM Mérida')

    def test_completar_perfil_bloquea_matricula_duplicada(self):
        self.crear_alumno(email='uno@cancun.tecnm.mx', num_control='21530010')
        otro = Usuario.objects.create_user(email='dos@cancun.tecnm.mx', nombre_completo='Dos')
        self.autenticar(otro)

        res = self.client.post(
            '/api/auth/completar_perfil/',
            {'rol': 'Alumno', 'numero_control': '21530010', 'procedencia': 'ITC'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_completar_perfil_externo_genera_id_automatico(self):
        user = Usuario.objects.create_user(email='invitado@ext.com', nombre_completo='Invitado')
        self.autenticar(user)

        res = self.client.post(
            '/api/auth/completar_perfil/',
            {'rol': 'externo', 'tipo_experiencia': 'Experiencia propia'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ext = Externo.objects.get(usuario=user)
        self.assertTrue(ext.numero_control.startswith('U'))
        self.assertEqual(len(ext.numero_control), 11)
        self.assertEqual(ext.estado_integracion, 'en_espera_asignacion')
        self.assertEqual(ext.organizacion, 'Independiente / Autodidacta')

    def test_mi_perfil_get_y_patch(self):
        user, _ = self.crear_alumno()
        self.autenticar(user)

        res_get = self.client.get('/api/auth/perfil/me/')
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data['numero_control'], '21530001')

        res_patch = self.client.patch(
            '/api/auth/perfil/me/',
            {'nombre_completo': 'Alumno Editado', 'procedencia': 'ITC Campus Norte'},
            format='json',
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.nombre_completo, 'Alumno Editado')
        self.assertEqual(user.alumno.procedencia, 'ITC Campus Norte')


class SuperAdminPermisosTests(AccountsBaseTestCase):
    def setUp(self):
        super().setUp()
        self.admin, _ = self.crear_instructor(email='admin@cancun.tecnm.mx', nombre='Super Admin', num_control='ADM-01')
        self.admin.is_superuser = True
        self.admin.save()

    def test_usuario_normal_no_puede_acceder_a_superadmin(self):
        alumno, _ = self.crear_alumno()
        self.autenticar(alumno)

        res = self.client.get('/api/auth/superadmin/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_superadmin_puede_promover_alumno_pero_no_a_externo(self):
        alumno, _ = self.crear_alumno()
        externo, _ = self.crear_externo()
        self.autenticar(self.admin)

        res_alumno = self.client.patch(
            f'/api/auth/superadmin/usuarios/{alumno.id}/',
            {'es_superadmin': True},
            format='json',
        )
        self.assertEqual(res_alumno.status_code, status.HTTP_200_OK)
        alumno.refresh_from_db()
        self.assertTrue(alumno.is_superuser)

        res_ext = self.client.patch(
            f'/api/auth/superadmin/usuarios/{externo.id}/',
            {'es_superadmin': True},
            format='json',
        )
        self.assertEqual(res_ext.status_code, status.HTTP_400_BAD_REQUEST)
        externo.refresh_from_db()
        # Verifica en BD que el bloqueo ocurrió antes de guardar
        self.assertFalse(externo.is_superuser)

    def test_superadmin_no_puede_autorevocarse(self):
        self.autenticar(self.admin)

        res = self.client.patch(
            f'/api/auth/superadmin/usuarios/{self.admin.id}/',
            {'es_superadmin': False},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)


class MisClasesYVinculoAcademicoTests(AccountsBaseTestCase):
    def test_instructor_crea_horarios_bloquea_duplicado_y_protege_idor(self):
        profe1, _ = self.crear_instructor(email='p1@cancun.tecnm.mx', num_control='INS-01')
        profe2, _ = self.crear_instructor(email='p2@cancun.tecnm.mx', num_control='INS-02')
        alumno, _ = self.crear_alumno()

        # Alumno no puede crear horarios
        self.autenticar(alumno)
        res_forb = self.client.post('/api/auth/instructor/horarios/', {'materia': 'Redes', 'horario': '9:00-10:00'}, format='json')
        self.assertEqual(res_forb.status_code, status.HTTP_403_FORBIDDEN)

        # Profe 1 crea horario
        self.autenticar(profe1)
        res_crea = self.client.post('/api/auth/instructor/horarios/', {'materia': 'Redes', 'horario': '9:00-10:00'}, format='json')
        self.assertEqual(res_crea.status_code, status.HTTP_201_CREATED)
        horario_id = res_crea.data['horario_id']

        # Duplicado exacto bloqueado
        res_dup = self.client.post('/api/auth/instructor/horarios/', {'materia': 'Redes', 'horario': '9:00-10:00'}, format='json')
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # Profe 2 no puede borrar horario de Profe 1 (IDOR)
        self.autenticar(profe2)
        res_idor = self.client.delete(f'/api/auth/instructor/horarios/{horario_id}/')
        self.assertEqual(res_idor.status_code, status.HTTP_404_NOT_FOUND)

    def test_vinculo_unico_cambio_de_horario_y_deteccion_de_horario_eliminado(self):
        profe, inst = self.crear_instructor()
        alumno_user, alumno = self.crear_alumno()

        h1 = HorarioClase.objects.create(instructor=inst, materia='Redes', horario='09:00 - 10:00')
        h2 = HorarioClase.objects.create(instructor=inst, materia='Redes', horario='15:00 - 16:00')

        self.autenticar(alumno_user)

        # Vinculación inicial a h1
        res_v1 = self.client.post('/api/auth/alumno/mi-vinculo/', {'horario_id': h1.id}, format='json')
        self.assertEqual(res_v1.status_code, status.HTTP_200_OK)

        # Cambio a h2 sin duplicar registro
        res_v2 = self.client.post('/api/auth/alumno/mi-vinculo/', {'horario_id': h2.id}, format='json')
        self.assertEqual(res_v2.status_code, status.HTTP_200_OK)
        self.assertEqual(VinculoAlumno.objects.filter(alumno=alumno).count(), 1)

        # Consulta de vínculo activo
        res_activo = self.client.get('/api/auth/alumno/mi-vinculo/')
        self.assertTrue(res_activo.data['vinculado'])
        self.assertFalse(res_activo.data['horario_eliminado'])
        self.assertEqual(res_activo.data['horario_id'], h2.id)

        # El instructor elimina h2 -> el alumno recibe alerta de horario eliminado
        self.autenticar(profe)
        res_del_h = self.client.delete(f'/api/auth/instructor/horarios/{h2.id}/')
        self.assertEqual(res_del_h.status_code, status.HTTP_200_OK)

        self.autenticar(alumno_user)
        res_alerta = self.client.get('/api/auth/alumno/mi-vinculo/')
        self.assertEqual(res_alerta.status_code, status.HTTP_200_OK)
        self.assertFalse(res_alerta.data['vinculado'])
        self.assertTrue(res_alerta.data['horario_eliminado'])
        self.assertIn('Redes', res_alerta.data['ultimo_registro'])

class EliminacionHibridaYDesactivacionTests(AccountsBaseTestCase):
    @patch('accounts.views.obtener_saldo_xp_real', return_value=-195)
    def test_alumno_con_xp_negativo_no_puede_eliminar_cuenta(self, _mock_xp):
        user, _ = self.crear_alumno(email='deudor@cancun.tecnm.mx', num_control='21530999')
        self.autenticar(user)

        res = self.client.delete('/api/auth/perfil/me/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res.data['codigo'], 'saldo_xp_negativo')
        self.assertEqual(res.data['xp_total'], -195)
        self.assertTrue(Usuario.objects.filter(id=user.id, is_active=True).exists())

    @patch('accounts.views.usuario_tiene_historial_institucional', return_value=False)
    @patch('accounts.views.obtener_saldo_xp_real', return_value=0)
    def test_usuario_sin_historial_se_elimina_fisicamente(self, _mock_xp, _mock_hist):
        user, _ = self.crear_alumno(email='limpio@cancun.tecnm.mx', num_control='21530888')
        user_id = user.id
        self.autenticar(user)

        res = self.client.delete('/api/auth/perfil/me/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['modo'], 'eliminacion_fisica')
        self.assertFalse(Usuario.objects.filter(id=user_id).exists())

    @patch('accounts.views.usuario_tiene_historial_institucional', return_value=True)
    @patch('accounts.views.obtener_saldo_xp_real', return_value=120)
    def test_usuario_con_historial_se_anonimiza_irreversiblemente(self, _mock_xp, _mock_hist):
        profe_user, inst = self.crear_instructor()
        user, alumno = self.crear_alumno(email='hist@cancun.tecnm.mx', num_control='21530777')
        h = HorarioClase.objects.create(instructor=inst, materia='SO', horario='10:00 - 11:00')
        VinculoAlumno.objects.create(alumno=alumno, horario_clase=h, respaldo_horario='Profe | SO')

        refresh = self.autenticar(user)
        res = self.client.delete('/api/auth/perfil/me/')

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['modo'], 'anonimizacion_irreversible')

        user.refresh_from_db()
        alumno.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertEqual(user.nombre_completo, 'Usuario eliminado')
        self.assertEqual(user.email, f'deleted_{user.id}@anon.local')
        self.assertEqual(alumno.numero_control, f'ANON-{user.id}')
        self.assertEqual(alumno.procedencia, '')
        self.assertFalse(VinculoAlumno.objects.filter(alumno=alumno).exists())

        # Su refresh token queda bloqueado inmediatamente
        res_ref = self.client.post('/api/auth/token/refresh/', {'refresh': str(refresh)}, format='json')
        self.assertEqual(res_ref.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_ref.data['codigo'], 'cuenta_desactivada')

    @patch('accounts.views.id_token.verify_oauth2_token')
    def test_superadmin_desactiva_sin_borrar_y_bloquea_login_y_refresh(self, mock_verify):
        admin, _ = self.crear_instructor(email='sa@cancun.tecnm.mx', num_control='ADM-99')
        admin.is_superuser = True
        admin.save()

        objetivo, _ = self.crear_alumno(email='target@cancun.tecnm.mx', num_control='21530666')
        refresh_objetivo = RefreshToken.for_user(objetivo)

        self.autenticar(admin)
        res_del = self.client.delete(f'/api/auth/superadmin/usuarios/{objetivo.id}/')
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)

        objetivo.refresh_from_db()
        # Conserva datos personales pero queda desactivado
        self.assertFalse(objetivo.is_active)
        self.assertEqual(objetivo.email, 'target@cancun.tecnm.mx')

        # Bloqueado en Google Login
        self.client.credentials()
        mock_verify.return_value = {'email': objetivo.email, 'name': objetivo.nombre_completo}
        res_login = self.client.post('/api/auth/google/', {'id_token': 'tok'}, format='json')
        self.assertEqual(res_login.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_login.data['codigo'], 'cuenta_desactivada')

        # Bloqueado en Refresh Token
        res_ref = self.client.post('/api/auth/token/refresh/', {'refresh': str(refresh_objetivo)}, format='json')
        self.assertEqual(res_ref.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_ref.data['codigo'], 'cuenta_desactivada')


class BE04TurnoDashboardYExternoReadOnlyTests(AccountsBaseTestCase):
    def test_turno_en_onboarding_y_mi_perfil_get_patch(self):
        user = Usuario.objects.create_user(email='turno@cancun.tecnm.mx', nombre_completo='Alumno Turno')
        self.autenticar(user)

        # Sin enviar turno -> default 'no_definido'
        res_onb = self.client.post(
            '/api/auth/completar_perfil/',
            {'rol': 'Alumno', 'numero_control': '21530401', 'procedencia': 'ITC'},
            format='json',
        )
        self.assertEqual(res_onb.status_code, status.HTTP_200_OK)
        self.assertEqual(res_onb.data['turno'], 'no_definido')

        # GET muestra turno 'no_definido' y activa mostrar_banner_turno
        res_get = self.client.get('/api/auth/perfil/me/')
        self.assertEqual(res_get.status_code, status.HTTP_200_OK)
        self.assertEqual(res_get.data['turno'], 'no_definido')
        self.assertTrue(res_get.data['mostrar_banner_turno'])

        # PATCH con turno inválido -> 400
        res_bad = self.client.patch('/api/auth/perfil/me/', {'turno': 'nocturno'}, format='json')
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)

        # PATCH válido a 'PM' (case-insensitive) -> apaga banner
        res_ok = self.client.patch('/api/auth/perfil/me/', {'turno': 'PM'}, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

        res_get2 = self.client.get('/api/auth/perfil/me/')
        self.assertEqual(res_get2.data['turno'], 'pm')
        self.assertFalse(res_get2.data['mostrar_banner_turno'])

    def test_externo_numero_control_es_automatico_11_chars_y_no_editable(self):
        user = Usuario.objects.create_user(email='ext.ro@empresa.com', nombre_completo='Externo Solo Lectura')
        self.autenticar(user)

        # Aunque envíe un numero_control manual en onboarding, el backend lo ignora y autogenera U + 10 dígitos
        res_onb = self.client.post(
            '/api/auth/completar_perfil/',
            {
                'rol': 'Externo',
                'numero_control': 'HACKED99999',
                'tipo_experiencia': 'Trabajo en el sector',
                'organizacion': 'Empresa X',
            },
            format='json',
        )
        self.assertEqual(res_onb.status_code, status.HTTP_200_OK)
        ext = Externo.objects.get(usuario=user)
        self.assertNotEqual(ext.numero_control, 'HACKED99999')
        self.assertTrue(ext.numero_control.startswith('U'))
        self.assertEqual(len(ext.numero_control), 11)
        id_original = ext.numero_control

        # Intentar cambiarlo en PATCH /perfil/me/ tampoco lo modifica
        res_patch = self.client.patch(
            '/api/auth/perfil/me/',
            {'numero_control': 'OTRO1234567', 'organizacion': 'Empresa Y'},
            format='json',
        )
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        ext.refresh_from_db()
        self.assertEqual(ext.numero_control, id_original)
        self.assertEqual(ext.organizacion, 'Empresa Y')

    def test_superadmin_dashboard_devuelve_xp_real_y_conteos_reales(self):
        admin, inst = self.crear_instructor(email='adm.dash@cancun.tecnm.mx', num_control='ADM-D4')
        admin.is_superuser = True
        admin.save()

        alumno_user, _ = self.crear_alumno(email='al.dash@cancun.tecnm.mx', num_control='21530499')
        evento = MacroEvento.objects.create(titulo='Semana Dash', estado='publicado', creado_por=admin)
        curso = Actividad.objects.create(
            macro_evento=evento, titulo='Curso 1', tipo='Curso', estado='publicada',
            instructor=inst, instructor_respaldo=inst, creado_por=admin,
        )
        taller = Actividad.objects.create(
            macro_evento=evento, titulo='Taller 1', tipo='Taller', estado='publicada',
            instructor=inst, instructor_respaldo=inst, creado_por=admin,
        )
        foro = Actividad.objects.create(
            macro_evento=evento, titulo='Foro 1', tipo='Foro', estado='publicada',
            instructor=inst, instructor_respaldo=inst, creado_por=admin,
        )

        InscripcionMacro.objects.create(usuario=alumno_user, macro_evento=evento)
        AsistenciaActividad.objects.create(usuario=alumno_user, actividad=curso, estado='terminado')
        AsistenciaActividad.objects.create(usuario=alumno_user, actividad=taller, estado='asistido')
        AsistenciaActividad.objects.create(usuario=alumno_user, actividad=foro, estado='asistido')
        HistorialXP.objects.create(
            usuario=alumno_user, cantidad=-195, tipo='penalizacion_inasistencia',
            clave_idempotencia='pen-dash-1', descripcion='Inasistencia',
        )

        self.autenticar(admin)
        res = self.client.get('/api/auth/superadmin/dashboard/?q=21530499')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['usuarios']), 1)

        ficha = res.data['usuarios'][0]
        resumen = ficha['resumen_actividades']
        self.assertEqual(resumen['xp_total'], -195)
        self.assertTrue(resumen['xp_es_negativo'])
        self.assertEqual(resumen['nivel'], 'Básico')
        self.assertEqual(resumen['total_macro_eventos'], 1)
        self.assertEqual(resumen['total_cursos'], 1)
        self.assertEqual(resumen['total_talleres'], 1)
        self.assertEqual(resumen['total_foros'], 1)
        self.assertEqual(ficha['detalles_perfil']['turno'], 'no_definido')


class BE05EstadoExternoEIntegracionTests(AccountsBaseTestCase):
    def test_externo_perfil_expone_estado_integracion_y_permiso_catalogo(self):
        user, ext = self.crear_externo(email='ext.est@empresa.com')
        self.autenticar(user)

        res = self.client.get('/api/auth/perfil/me/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['estado_integracion'], 'en_espera_asignacion')
        self.assertFalse(res.data['puede_ver_catalogo'])
        self.assertIn('Estamos esperando que te asignen una actividad', res.data['mensaje_estado_externo'])

        ext.estado_integracion = 'invitado_integracion'
        ext.save(update_fields=['estado_integracion'])

        res2 = self.client.get('/api/auth/perfil/me/')
        self.assertTrue(res2.data['puede_ver_catalogo'])
        self.assertIn('Terminaste tu actividad', res2.data['mensaje_estado_externo'])

    def test_externo_integrarse_transicion_y_bloqueos(self):
        user, ext = self.crear_externo(email='ext.int@empresa.com')
        self.autenticar(user)

        # En espera -> 403
        res_block = self.client.post('/api/auth/externo/integrarse/')
        self.assertEqual(res_block.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res_block.data['codigo'], 'externo_pendiente_de_actividad')

        # En invitado_integracion -> 200 y pasa a 'integrado'
        ext.estado_integracion = 'invitado_integracion'
        ext.save(update_fields=['estado_integracion'])

        res_ok = self.client.post('/api/auth/externo/integrarse/')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data['estado_integracion'], 'integrado')
        self.assertTrue(res_ok.data['puede_ver_catalogo'])
        ext.refresh_from_db()
        self.assertEqual(ext.estado_integracion, 'integrado')


