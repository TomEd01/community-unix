from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum, Count
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
#Librerias de Google
from google.auth.transport import requests
from google.oauth2 import id_token
#Modelos locales
from .serializers import GoogleAuthSerializer, CompletarPerfilSerializer, PerfilUpdateSerializer,HorarioClaseSerializer, VincularHorarioSerializer, SuperAdminPrivilegioSerializer
from .models import Usuario, Alumno, Instructor, Externo, HorarioClase, VinculoAlumno
from .permissions import EsSuperAdmin
from events.invitaciones import obtener_estado_externo_payload
from events.niveles import obtener_resumen_nivel_usuario, TURNOS_ETIQUETAS, calcular_nivel_desde_xp
from events.models import Actividad, ActividadExpositor, ActividadResponsable, AsistenciaActividad, Folio, HistorialXP, InscripcionMacro, InvitacionExpositor, MacroEvento, Notificacion, SolicitudExpositor, AsistenciaCorreccion
#Libreria para crear un JSON Web Token (JWT)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

def obtener_saldo_xp_real(usuario):
    # Devuelve el saldo real de XP del usuario (permite valores negativos).
    return HistorialXP.objects.filter(usuario=usuario).aggregate(
        total=Sum('cantidad')
    )['total'] or 0

def usuario_tiene_historial_institucional(usuario):
    # Verifica si el usuario cuenta con cualquier registro histórico en la plataforma.
    if (
        InscripcionMacro.objects.filter(usuario=usuario).exists()
        or AsistenciaActividad.objects.filter(Q(usuario=usuario) | Q(registrada_por=usuario)).exists()
        or Folio.objects.filter(Q(usuario=usuario) | Q(emitido_por=usuario)).exists()
        or HistorialXP.objects.filter(Q(usuario=usuario) | Q(creado_por=usuario)).exists()
        or SolicitudExpositor.objects.filter(Q(usuario=usuario) | Q(revisado_por=usuario)).exists()
        or MacroEvento.objects.filter(creado_por=usuario).exists()
        or Actividad.objects.filter(creado_por=usuario).exists()
    ):
        return True

    # Valido antes de que se borre fisicamente a un miembro de la comunidad que aparezca un expositor legado
    if hasattr(usuario, 'instructor') and Actividad.objects.filter(instructor=usuario.instructor).exists():
        return True
    if hasattr(usuario, 'alumno') and Actividad.objects.filter(expositor=usuario.alumno).exists():
        return True
    if hasattr(usuario, 'externo') and Actividad.objects.filter(expositor_externo=usuario.externo).exists():
        return True

    if (
        ActividadResponsable.objects.filter(Q(usuario=usuario) | Q(asignado_por=usuario)).exists()
        or ActividadExpositor.objects.filter(Q(usuario=usuario) | Q(asignado_por=usuario)).exists()
        or Notificacion.objects.filter(usuario=usuario).exists()
        or InvitacionExpositor.objects.filter(
            Q(usuario_invitado=usuario)
            | Q(usuario_reclamante=usuario)
            | Q(creado_por=usuario)
            | Q(revocado_por=usuario)
        ).exists()
        or AsistenciaActividad.objects.filter(
            Q(usuario=usuario)
            | Q(registrada_por=usuario)
            | Q(instructor_academico=usuario)
            | Q(instructor_lista=usuario)
        ).exists()
        or AsistenciaCorreccion.objects.filter(corregido_por=usuario).exists()
    ):
        return True

    if hasattr(usuario, 'instructor') and Actividad.objects.filter(instructor_respaldo=usuario.instructor).exists():
        return True
    
    return False

class GoogleLoginView(generics.CreateAPIView):
    serializer_class = GoogleAuthSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data.get("id_token")
        rol = serializer.validated_data.get("rol", "Externo")

        try:
            # Verificamos el token con Google
            idinfo = id_token.verify_oauth2_token(token, requests.Request(), settings.GOOGLE_CLIENT_ID)
            
            # Si Google aprueba el token, nos devuelve un diccionario con los datos
            email = idinfo['email']
            nombre = idinfo.get('name', '')

            # Buscamos si el usuario ya existe o lo creamos
            user, created = Usuario.objects.get_or_create(
                email=email,
                defaults={
                    'nombre_completo': nombre,
                    'rol': rol,
                }
            )

            if created:
                # Asigno una contraseña inutilizable ya que la autenticación depende de Google
                user.set_unusable_password()
                user.save()

            if not user.is_active:
                return Response(
                    {
                        "error": "Tu cuenta se encuentra desactivada. Contacta a un administrador.",
                        "codigo": "cuenta_desactivada",
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

            # Verifico si el usuario realmente completó su registro en alguna de las tablas de rol
            tiene_perfil = (
                Alumno.objects.filter(usuario=user).exclude(numero_control='').exists() or
                Instructor.objects.filter(usuario=user).exclude(numero_control='').exists() or
                Externo.objects.filter(usuario=user).exclude(numero_control='').exists()
            )
            # Si es nuevo o dejó el formulario a medias anteriormente, lo envío al onboarding
            necesita_onboarding = created or not tiene_perfil

            # Generamos los tokens de sesión de nuestro backend (JWT)
            refresh = RefreshToken.for_user(user)
            token_acceso = str(refresh.access_token)

            turno_actual = None
            mostrar_banner_turno = False
            if (user.rol or '').capitalize() == 'Alumno' and hasattr(user, 'alumno'):
                turno_actual = user.alumno.turno
                mostrar_banner_turno = turno_actual == 'no_definido'
            info_externo = None
            if (user.rol or '').capitalize() == 'Externo' and hasattr(user, 'externo'):
                info_externo = obtener_estado_externo_payload(user.externo)
            
            return Response({
                "mensaje": "Autenticación exitosa",
                "Email": user.email,
                "Nombre": user.nombre_completo,
                "Rol": user.rol,
                "Nuevo": necesita_onboarding,
                "es_superadmin": user.is_superuser,
                "nivel": obtener_resumen_nivel_usuario(user),
                "turno": turno_actual,
                "mostrar_banner_turno": mostrar_banner_turno,
                "estado_integracion": info_externo["estado_integracion"] if info_externo else None,
                "estado_integracion_etiqueta": info_externo["estado_integracion_etiqueta"] if info_externo else None,
                "puede_ver_catalogo": True if (user.is_superuser or info_externo is None) else info_externo["puede_ver_catalogo"],
                "mensaje_estado_externo": info_externo["mensaje_estado_externo"] if info_externo else None,
                "token": token_acceso,
                "refresh": str(refresh),
                "expira_en_segundos": int(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds()),
                }, status=status.HTTP_200_OK)

        except ValueError:
            # Si el token es inválido o expiró
            return Response({"error": "Token de Google inválido"}, status=status.HTTP_400_BAD_REQUEST)

class RenovarTokenView(TokenRefreshView):
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):

        raw_refresh = request.data.get("refresh")
        if raw_refresh:
            try:
                token_obj = RefreshToken(raw_refresh)
                user_id = token_obj.get("user_id")
                if not Usuario.objects.filter(id=user_id, is_active=True).exists():
                    return Response(
                        {
                            "error": "Tu cuenta se encuentra desactivada. No es posible renovar la sesión.",
                            "codigo": "cuenta_desactivada",
                        },
                        status=status.HTTP_401_UNAUTHORIZED
                    )
            except (TokenError, InvalidToken):
                pass

        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, InvalidToken):
            return Response(
                {
                    "error": "Tu sesión ha expirado. Por favor, inicia sesión nuevamente.",
                    "codigo": "sesion_expirada",
                },
                status=status.HTTP_401_UNAUTHORIZED
            )

        datos = serializer.validated_data
        return Response(
            {
                "mensaje": "Sesión renovada correctamente.",
                "token": datos["access"],
                "access": datos["access"],
                "refresh": datos.get("refresh"),
                "expira_en_segundos": int(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds()),
            },
            status=status.HTTP_200_OK
        )

class CompletarPerfilView(APIView):
    # Se exige el token JWT: Si la petición no trae un token válido, 
    # Django la rechaza automáticamente con un error 401 Unauthorized.
    permission_classes = [IsAuthenticated]
    def post(self, request):
        # Si envían un array, código malicioso o campos ocultos, DRF aborta aquí mismo (raise_exception=True)
        serializer = CompletarPerfilSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Se extrae los datos ya limpios y seguros
        safe_data = serializer.validated_data
        
        rol = safe_data.get('rol').capitalize()
        """
            BOLA/IDOR SOLUCIONADO: Ya no buscamos al usuario por el email del JSON.
            request.user es la identidad criptográfica verificada por el Token JWT.
            Es imposible que un usuario modifique a otro.
        """
        user = request.user

        # Limpio el número de control y exijo que Alumno e Instructor envíen un ID real antes de tocar la BD
        num_control_limpio = (safe_data.get('numero_control') or '').strip()
        if rol in ['Alumno', 'Instructor'] and not num_control_limpio:
            return Response(
                {"error": "El número de control o ID es obligatorio para completar el registro."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Lógica de procedencia (aplica para alumno e instructor)
        procedencia_seleccion = safe_data.get('procedencia')
        # Si el combobox dice "Otra institución", guardamos lo que escribió en el campo extra
        if procedencia_seleccion == 'Otra institución':
            procedencia_final = (safe_data.get('nombre_institucion') or '').strip() or 'No especificada'
        else:
            procedencia_final = procedencia_seleccion

        # Guardo en base de datos usando defaults para evitar asignación masiva y capturo matrículas duplicadas
        try:
            # Uso transaction.atomic() para que user.save() y el perfil de rol se guarden juntos o no se guarde nada
            with transaction.atomic():
                if rol == 'Alumno':
                    Alumno.objects.update_or_create(
                        usuario=user,
                        defaults={
                            'numero_control': num_control_limpio,
                            'turno': safe_data.get('turno') or 'no_definido',
                            'procedencia': procedencia_final
                        }
                    )
                
                elif rol == 'Instructor':
                    # Resuelvo la lógica dinámica para el grado académico
                    grado_seleccion = (safe_data.get('grado_academico') or '').strip()
                    if grado_seleccion == 'Otro':
                        grado_final = (safe_data.get('especifica_grado') or '').strip() or 'No especificado'
                    else:
                        grado_final = grado_seleccion

                    Instructor.objects.update_or_create(
                        usuario=user,
                        defaults={
                            'numero_control': num_control_limpio,
                            'procedencia': procedencia_final,
                            'departamento': (safe_data.get('departamento') or '').strip(),
                            'especialidad': (safe_data.get('especialidad') or '').strip(),
                            'grado_academico': grado_final
                        }
                    )
                    
                elif rol == 'Externo':
                    tipo_exp = (safe_data.get('tipo_experiencia') or '').strip()
                    # Si es experiencia propia, asigno el valor por defecto
                    if tipo_exp == 'Experiencia propia':
                        org_final = 'Independiente / Autodidacta'
                    else:
                        org_final = (safe_data.get('organizacion') or '').strip()

                    Externo.objects.update_or_create(
                        usuario=user,
                        defaults={
                            'tipo_experiencia': tipo_exp,
                            'organizacion': org_final
                        }
                    )
                else:
                    return Response({"error": "Rol inválido"}, status=status.HTTP_400_BAD_REQUEST)
                # Solo cuando el perfil con su ID se guardó sin errores, actualizo y guardo el Usuario principal
                nuevo_nombre = (safe_data.get('nombre_completo') or '').strip()
                if nuevo_nombre:
                    user.nombre_completo = nuevo_nombre
                user.rol = rol
                user.save()
        except IntegrityError:
            # Capturo el error si intentan registrar un número de control que ya pertenece a otra cuenta
            return Response(
                {"error": "El ID o número de control ingresado ya está registrado por otro usuario."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Confirmo que el perfil quedó guardado correctamente
        return Response({
            "mensaje": "Perfil completado exitosamente",
            "rol_confirmado": user.rol,
            "nombre_actualizado": user.nombre_completo,
            "es_superadmin": user.is_superuser,
            "turno": user.alumno.turno if rol == 'Alumno' and hasattr(user, 'alumno') else None,
            "numero_control": (
                user.externo.numero_control if rol == 'Externo' and hasattr(user, 'externo')
                else (user.alumno.numero_control if rol == 'Alumno' and hasattr(user, 'alumno')
                      else (user.instructor.numero_control if rol == 'Instructor' and hasattr(user, 'instructor') else None))
            ),
            "estado_integracion": (
                user.externo.estado_integracion if rol == 'Externo' and hasattr(user, 'externo') else None
            ),
            "puede_ver_catalogo": (
                obtener_estado_externo_payload(user.externo)["puede_ver_catalogo"]
                if rol == 'Externo' and hasattr(user, 'externo') else True
            ),
        }, status=status.HTTP_200_OK)

class MiPerfilView(APIView):
    # EXIGIMOS EL TOKEN JWT. Sin él, nadie entra.
    permission_classes = [IsAuthenticated]
    def get(self,request):
        # Devolvemos los datos actuales del usuario para que Flutter rellene los TextFields.
        user = request.user
        rol = user.rol.capitalize() if isinstance(user.rol, str) else ''
        # Datos base que todos tienen
        data = {
            "email": user.email,
            "nombre_completo": user.nombre_completo,
            "rol": user.rol,
            "es_superadmin": user.is_superuser,
            "nivel": obtener_resumen_nivel_usuario(user),
        }
        try:
            if rol == 'Alumno':
                alumno = Alumno.objects.get(usuario=user)
                data['numero_control'] = alumno.numero_control
                data['procedencia'] = alumno.procedencia
                data['turno'] = alumno.turno
                data['turno_etiqueta'] = TURNOS_ETIQUETAS.get(alumno.turno, 'No definido')
                data['mostrar_banner_turno'] = alumno.turno == 'no_definido'
                
            elif rol == 'Instructor':
                instructor = Instructor.objects.get(usuario=user)
                data['numero_control'] = instructor.numero_control
                data['procedencia'] = instructor.procedencia
                data['departamento'] = instructor.departamento
                data['especialidad'] = instructor.especialidad
                data['grado_academico'] = instructor.grado_academico
                
            elif rol == 'Externo':
                externo = Externo.objects.get(usuario=user)
                data['numero_control'] = externo.numero_control # Es el U+UUID
                data['tipo_experiencia'] = externo.tipo_experiencia
                data['organizacion'] = externo.organizacion
                data.update(obtener_estado_externo_payload(externo))
            else:
                return Response({"error": "Rol de usuario no válido"}, status=status.HTTP_400_BAD_REQUEST)
        except (Alumno.DoesNotExist, Instructor.DoesNotExist, Externo.DoesNotExist):
            return Response({"error": "Perfil detallado no encontrado"}, status=status.HTTP_404_NOT_FOUND)
        return Response(data, status=status.HTTP_200_OK)
    def patch(self, request):
        # Identifico al usuario autenticado y su rol actual desde el token JWT
        user = request.user
        rol = user.rol.capitalize() if isinstance(user.rol, str) else user.rol
        # Recibe solo los datos que el usuario modifico y los guarda con la capa de seguridad
        serializer = PerfilUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        # Función auxiliar con la que limpio espacios en blanco antes de evaluar si el dato es válido
        def limpiar_texto(campo):
            valor = safe_data.get(campo)
            return valor.strip() if isinstance(valor, str) else None

        # Actualizo mi nombre_completo solo si fue enviado con texto real (sin puros espacios)
        nuevo_nombre = limpiar_texto('nombre_completo')
        if nuevo_nombre:
            user.nombre_completo = nuevo_nombre
            user.save()
        # Resuelvo la procedencia solo si enviaron ese campo o el nombre de la institución en la petición
        procedencia_seleccion = limpiar_texto('procedencia')
        if procedencia_seleccion == 'Otra institución' or (not procedencia_seleccion and limpiar_texto('nombre_institucion')):
            procedencia_final = limpiar_texto('nombre_institucion')
        else:
            procedencia_final = procedencia_seleccion
        # Actualizo según el rol conservando mis datos actuales en la BD como respaldo
        try:
            if rol == 'Alumno':
                alumno = Alumno.objects.get(usuario=user)
                alumno.procedencia = procedencia_final or alumno.procedencia
                if 'turno' in safe_data:
                    # FR-007: actualizar turno no altera ni cancela inscripciones o asistencias previas
                    alumno.turno = safe_data['turno']
                alumno.save()
            elif rol == 'Instructor':
                instructor = Instructor.objects.get(usuario=user)
                # Si algún campo no viene en la petición o viene vacío, mantengo el valor actual del instructor
                instructor.procedencia = procedencia_final or instructor.procedencia
                instructor.departamento = limpiar_texto('departamento') or instructor.departamento
                instructor.especialidad = limpiar_texto('especialidad') or instructor.especialidad

                grado_seleccion = limpiar_texto('grado_academico')
                if grado_seleccion == 'Otro' or (not grado_seleccion and limpiar_texto('especifica_grado')):
                    instructor.grado_academico = limpiar_texto('especifica_grado') or instructor.grado_academico
                elif grado_seleccion:
                    instructor.grado_academico = grado_seleccion

                instructor.save()
            elif rol == 'Externo':
                externo = Externo.objects.get(usuario=user)
                
                tipo_exp_enviada = limpiar_texto('tipo_experiencia')
                org_enviada = limpiar_texto('organizacion')
                # Si me envían explícitamente 'Experiencia propia', limpio la organización por defecto
                if tipo_exp_enviada == 'Experiencia propia':
                    externo.tipo_experiencia = 'Experiencia propia'
                    externo.organizacion = 'Independiente / Autodidacta'
                # Si me envían una organización nueva (aunque no manden tipo_experiencia en el PATCH), la actualizo
                elif org_enviada:
                    externo.tipo_experiencia = tipo_exp_enviada or 'Trabajo en el sector'
                    externo.organizacion = org_enviada
                # Si solo cambiaron el tipo de experiencia sin mandar organización nueva, conservo la actual
                elif tipo_exp_enviada:
                    externo.tipo_experiencia = tipo_exp_enviada

                externo.save()
        except (Alumno.DoesNotExist, Instructor.DoesNotExist, Externo.DoesNotExist):
            return Response({"error": "No se pudo actualizar el perfil detallado"}, status=status.HTTP_404_BAD_REQUEST)
        return Response({
            "mensaje": "Perfil actualizado correctamente",
            "nombre_actualizado": user.nombre_completo
        }, status=status.HTTP_200_OK)
    def delete(self, request):
        # Eliminación híbrida de cuenta propia.
        user = request.user
        rol = (user.rol or '').capitalize()

        # Candado exclusivo para Alumno con deuda de XP (< 0)
        if rol == 'Alumno':
            xp_real = obtener_saldo_xp_real(user)
            if xp_real < 0:
                return Response(
                    {
                        "error": "No puedes eliminar tu cuenta mientras tengas un saldo negativo de XP. Regulariza tu saldo a 0 XP o más para continuar.",
                        "codigo": "saldo_xp_negativo",
                        "xp_total": xp_real,
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

        # En caso de no tener historial institucional -> borrado físico completo
        if not usuario_tiene_historial_institucional(user):
            email_eliminado = user.email
            user.delete()
            return Response(
                {
                    "mensaje": "Cuenta eliminada permanentemente sin dejar rastro.",
                    "modo": "eliminacion_fisica",
                    "email_eliminado": email_eliminado,
                },
                status=status.HTTP_200_OK
            )

        # Caso con historial historial -> soft delete + anonimización irreversible ("cascarón vacío")
        with transaction.atomic():
            correo_anon = f"deleted_{user.id}@anon.local"
            id_anon = f"ANON-{user.id}"

            user.nombre_completo = "Usuario eliminado"
            user.email = correo_anon
            user.is_active = False
            user.is_superuser = False
            user.is_staff = False
            user.set_unusable_password()
            user.save()

            if hasattr(user, 'alumno'):
                alumno = user.alumno
                VinculoAlumno.objects.filter(alumno=alumno).delete()
                alumno.numero_control = id_anon
                alumno.procedencia = ""
                alumno.save(update_fields=['numero_control', 'procedencia'])

            if hasattr(user, 'instructor'):
                instructor = user.instructor
                # Elimina únicamente horarios sin alumnos vinculados para no romper avisos activos
                HorarioClase.objects.filter(instructor=instructor, alumnos_vinculados__isnull=True).delete()
                instructor.numero_control = id_anon
                instructor.procedencia = ""
                instructor.departamento = ""
                instructor.especialidad = ""
                instructor.grado_academico = ""
                instructor.save(update_fields=[
                    'numero_control', 'procedencia', 'departamento', 'especialidad', 'grado_academico'
                ])

            if hasattr(user, 'externo'):
                Externo.objects.filter(usuario=user).update(
                    numero_control=id_anon,
                    tipo_experiencia="",
                    organizacion="",
                )

        return Response(
            {
                "mensaje": "Tu cuenta fue desactivada y tus datos personales fueron anonimizados de forma irreversible, conservando el historial institucional.",
                "modo": "anonimizacion_irreversible",
            },
            status=status.HTTP_200_OK
        )

class InstructorHorariosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Verifico que quien consulta sea realmente un Instructor registrado
        if request.user.rol != 'Instructor':
            return Response(
                {"error": "Solo los instructores pueden consultar sus paneles de horarios."}, 
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            instructor = Instructor.objects.get(usuario=request.user)
        except Instructor.DoesNotExist:
            return Response({"error": "Perfil de instructor no encontrado."}, status=status.HTTP_404_NOT_FOUND)

        # Obtengo todos sus bloques de horario y precargo los alumnos vinculados para optimizar la consulta
        horarios = HorarioClase.objects.filter(instructor=instructor).prefetch_related(
            'alumnos_vinculados__alumno__usuario'
        ).order_by('id')

        resultado = []
        for bloque in horarios:
            lista_alumnos = []
            for vinculo in bloque.alumnos_vinculados.all():
                alumno_obj = vinculo.alumno
                lista_alumnos.append({
                    "alumno_id": alumno_obj.id,
                    "nombre_completo": alumno_obj.usuario.nombre_completo,
                    "email": alumno_obj.usuario.email,
                    "numero_control": alumno_obj.numero_control,
                    "procedencia": alumno_obj.procedencia,
                    "fecha_vinculacion": vinculo.actualizado_en,
                })

            resultado.append({
                "horario_id": bloque.id,
                "materia": bloque.materia,
                "horario": bloque.horario,
                "total_alumnos": len(lista_alumnos),
                "alumnos": lista_alumnos
            })

        return Response({
            "instructor": request.user.nombre_completo,
            "bloques_horarios": resultado
        }, status=status.HTTP_200_OK)

    def post(self, request):
        # Permito únicamente a los Instructores dar de alta bloques de horario
        if request.user.rol != 'Instructor':
            return Response(
                {"error": "Solo los instructores pueden crear horarios de clase."}, 
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = HorarioClaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        safe_data = serializer.validated_data

        try:
            instructor = Instructor.objects.get(usuario=request.user)
            with transaction.atomic():
                nuevo_bloque = HorarioClase.objects.create(
                    instructor=instructor,
                    materia=safe_data['materia'],
                    horario=safe_data['horario']
                )
        except Instructor.DoesNotExist:
            return Response({"error": "Perfil de instructor no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        except IntegrityError:
            return Response(
                {"error": "Ya tienes registrado este mismo horario para esa materia."}, 
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            "mensaje": "Horario de clase creado correctamente.",
            "horario_id": nuevo_bloque.id,
            "materia": nuevo_bloque.materia,
            "horario": nuevo_bloque.horario
        }, status=status.HTTP_201_CREATED)

class InstructorHorarioDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, horario_id):
        # Valido que el Instructor solo pueda borrar sus propios horarios (Prevención de BOLA/IDOR)
        if request.user.rol != 'Instructor':
            return Response({"error": "No tienes permiso para realizar esta acción."}, status=status.HTTP_403_FORBIDDEN)

        try:
            instructor = Instructor.objects.get(usuario=request.user)
            bloque = HorarioClase.objects.get(id=horario_id, instructor=instructor)
        except (Instructor.DoesNotExist, HorarioClase.DoesNotExist):
            return Response(
                {"error": "El horario no existe o no pertenece a tu cuenta."}, 
                status=status.HTTP_404_NOT_FOUND
            )

        # Al borrar el bloque, los alumnos vinculados pasan a horario_clase=None automáticamente (SET_NULL)
        bloque.delete()

        return Response({
            "mensaje": "Horario eliminado. Los alumnos vinculados recibirán el aviso para elegir un nuevo horario."
        }, status=status.HTTP_200_OK)

class CatalogoProfesoresView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Acepto cualquiera de los parámetros comunes por si Flutter envía ?q=, ?search=, ?nombre= o ?busqueda=
        busqueda = (
            request.query_params.get('q') or 
            request.query_params.get('search') or 
            request.query_params.get('nombre') or 
            request.query_params.get('busqueda') or 
            ''
        ).strip()

        instructores_qs = Instructor.objects.select_related('usuario').prefetch_related('horarios').all().order_by('usuario__nombre_completo')
        # Búsqueda triple: por Nombre, Correo o Número de Control del Instructor
        if busqueda:
            instructores_qs = instructores_qs.filter(
                Q(usuario__nombre_completo__icontains=busqueda) |
                Q(usuario__email__icontains=busqueda) |
                Q(numero_control__icontains=busqueda)
            )

        catalogo = []
        for inst in instructores_qs:
            bloques = [
                {
                    "horario_id": h.id,
                    "materia": h.materia,
                    "horario": h.horario,
                    "etiqueta_completa": f"{h.horario} - {h.materia}"
                }
                for h in inst.horarios.all()
            ]
            # Solo muestro en la lista a los profesores que ya dieron de alta al menos un horario
            if bloques:
                catalogo.append({
                    "instructor_id": inst.id,
                    "nombre_instructor": inst.usuario.nombre_completo,
                    "email": inst.usuario.email,
                    "numero_control": inst.numero_control,
                    "departamento": inst.departamento,
                    "horarios_disponibles": bloques
                })

        return Response(catalogo, status=status.HTTP_200_OK)

class MiVinculoAlumnoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Consulto el estado actual de vinculación del alumno autenticado
        if request.user.rol != 'Alumno':
            return Response({"error": "Esta sección es exclusiva para alumnos."}, status=status.HTTP_403_FORBIDDEN)

        try:
            alumno = Alumno.objects.get(usuario=request.user)
            vinculo = VinculoAlumno.objects.select_related(
                'horario_clase__instructor__usuario'
            ).get(alumno=alumno)
        except Alumno.DoesNotExist:
            return Response({"error": "Perfil de alumno no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        except VinculoAlumno.DoesNotExist:
            # Caso 1: El alumno nunca se ha vinculado o ya se desvinculó manualmente
            return Response({
                "vinculado": False,
                "horario_eliminado": False,
                "mensaje": "Aún no estás vinculado con ningún profesor."
            }, status=status.HTTP_200_OK)

        # Caso 2: El alumno estaba vinculado, pero el profesor borró ese horario al terminar el semestre
        if vinculo.horario_clase is None:
            return Response({
                "vinculado": False,
                "horario_eliminado": True,
                "ultimo_registro": vinculo.respaldo_horario,
                "alerta": "Ups, al parecer ya no da clases durante este horario, ¿Deseas vincularte con otro profesor?"
            }, status=status.HTTP_200_OK)

        # Caso 3: El vínculo está activo y en orden
        bloque = vinculo.horario_clase
        profesor = bloque.instructor.usuario.nombre_completo
        return Response({
            "vinculado": True,
            "horario_eliminado": False,
            "horario_id": bloque.id,
            "nombre_profesor": profesor,
            "materia": bloque.materia,
            "horario": bloque.horario
        }, status=status.HTTP_200_OK)

    def post(self, request):
        # Vinculo al alumno o actualizo automáticamente su horario si se equivocó de hora ("dedos rápidos")
        if request.user.rol != 'Alumno':
            return Response({"error": "Solo los alumnos pueden vincularse a un horario."}, status=status.HTTP_403_FORBIDDEN)

        serializer = VincularHorarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        horario_id = serializer.validated_data['horario_id']

        try:
            alumno = Alumno.objects.get(usuario=request.user)
            bloque = HorarioClase.objects.select_related('instructor__usuario').get(id=horario_id)
        except Alumno.DoesNotExist:
            return Response({"error": "Perfil de alumno no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        except HorarioClase.DoesNotExist:
            return Response({"error": "El horario seleccionado no existe o ya fue eliminado."}, status=status.HTTP_404_NOT_FOUND)

        texto_respaldo = f"{bloque.instructor.usuario.nombre_completo} | {bloque.horario} ({bloque.materia})"

        # update_or_create mueve al alumno de horario/profesor limpiamente sin duplicarlo jamás
        VinculoAlumno.objects.update_or_create(
            alumno=alumno,
            defaults={
                'horario_clase': bloque,
                'respaldo_horario': texto_respaldo
            }
        )

        return Response({
            "mensaje": "Te has vinculado correctamente al horario de clase.",
            "profesor": bloque.instructor.usuario.nombre_completo,
            "materia": bloque.materia,
            "horario": bloque.horario
        }, status=status.HTTP_200_OK)

    def delete(self, request):
        # Permito que el alumno se desvincule manualmente al finalizar el semestre
        if request.user.rol != 'Alumno':
            return Response({"error": "Acción permitida solo para alumnos."}, status=status.HTTP_403_FORBIDDEN)

        try:
            alumno = Alumno.objects.get(usuario=request.user)
            vinculo = VinculoAlumno.objects.get(alumno=alumno)
            vinculo.delete()
            return Response({"mensaje": "Te has desvinculado del profesor correctamente."}, status=status.HTTP_200_OK)
        except (Alumno.DoesNotExist, VinculoAlumno.DoesNotExist):
            return Response({"error": "No tienes ningún vínculo activo para eliminar."}, status=status.HTTP_404_NOT_FOUND)

class SuperAdminDashboardView(APIView):
    # Exijo autenticación JWT y que el usuario tenga is_superuser = True en Supabase
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def get(self, request):
        # Calculo las métricas generales para la pestaña de Inicio
        metricas = {
            "total_usuarios": Usuario.objects.count(),
            "total_alumnos": Alumno.objects.count(),
            "total_instructores": Instructor.objects.count(),
            "total_externos": Externo.objects.count(),
            "total_superadmins": Usuario.objects.filter(is_superuser=True).count(),
            "total_horarios_activos": HorarioClase.objects.count(),
        }

        # Capturo los filtros de la barra de búsqueda y los botones (Todos, Alumno, Maestro, Externo)
        busqueda = request.query_params.get('q', '').strip()
        filtro_rol = request.query_params.get('rol', '').strip()

        usuarios_qs = Usuario.objects.select_related(
            'alumno__vinculo__horario_clase__instructor__usuario',
            'instructor',
            'externo'
        ).all().order_by('-id')

        # Buscador triple: busca por Nombre, Correo o ID / Número de control en cualquiera de los 3 roles
        if busqueda:
            usuarios_qs = usuarios_qs.filter(
                Q(nombre_completo__icontains=busqueda) |
                Q(email__icontains=busqueda) |
                Q(alumno__numero_control__icontains=busqueda) |
                Q(instructor__numero_control__icontains=busqueda) |
                Q(externo__numero_control__icontains=busqueda)
            )
        
        # Normalizo el filtro por si el frontend envía "Maestro" o "Todos" desde los botones
        if filtro_rol and filtro_rol.lower() != 'todos':
            if filtro_rol.lower() == 'maestro':
                filtro_rol = 'Instructor'
            usuarios_qs = usuarios_qs.filter(rol__iexact=filtro_rol)

        # Construyo el directorio con la información de la tarjeta y la ficha para el menú de 3 puntos (...)
        usuarios_lista = list(usuarios_qs)
        usuario_ids = [u.id for u in usuarios_lista]

        # Pre-agregaciones sin N+1 para métricas reales de XP y actividades
        xp_por_usuario = {
            fila['usuario_id']: fila['total'] or 0
            for fila in HistorialXP.objects.filter(usuario_id__in=usuario_ids)
            .values('usuario_id')
            .annotate(total=Sum('cantidad'))
        }
        macros_por_usuario = {
            fila['usuario_id']: fila['total']
            for fila in InscripcionMacro.objects.filter(usuario_id__in=usuario_ids)
            .values('usuario_id')
            .annotate(total=Count('id'))
        }
        actividades_por_usuario = {}
        for fila in (
            AsistenciaActividad.objects.filter(usuario_id__in=usuario_ids)
            .values('usuario_id', 'actividad__tipo')
            .annotate(total=Count('id'))
        ):
            uid = fila['usuario_id']
            bucket = actividades_por_usuario.setdefault(uid, {'cursos': 0, 'talleres': 0, 'foros': 0})
            tipo_act = (fila['actividad__tipo'] or '').lower()
            if tipo_act == 'curso':
                bucket['cursos'] += fila['total']
            elif tipo_act == 'taller':
                bucket['talleres'] += fila['total']
            elif tipo_act in ('foro', 'exposicion'):
                bucket['foros'] += fila['total']

        directorio = []
        for u in usuarios_lista:
            numero_control = None
            info_personal = {}

            if hasattr(u, 'alumno'):
                numero_control = u.alumno.numero_control
                vinculo = getattr(u.alumno, 'vinculo', None)
                profe_vinculado = (
                    f"{vinculo.horario_clase.instructor.usuario.nombre_completo} ({vinculo.horario_clase.horario} - {vinculo.horario_clase.materia})"
                    if vinculo and vinculo.horario_clase else "Sin profesor vinculado"
                )
                info_personal = {
                    "procedencia": u.alumno.procedencia,
                    "turno": u.alumno.turno,
                    "turno_etiqueta": TURNOS_ETIQUETAS.get(u.alumno.turno, 'No definido'),
                    "profesor_actual": profe_vinculado,
                }
            elif hasattr(u, 'instructor'):
                numero_control = u.instructor.numero_control
                info_personal = {
                    "procedencia": u.instructor.procedencia,
                    "departamento": u.instructor.departamento,
                    "especialidad": u.instructor.especialidad,
                    "grado_academico": u.instructor.grado_academico,
                }
            elif hasattr(u, 'externo'):
                numero_control = u.externo.numero_control
                info_personal = {
                    "tipo_experiencia": u.externo.tipo_experiencia,
                    "organizacion": u.externo.organizacion,
                    "estado_integracion": u.externo.estado_integracion,
                }

            rol_cap = (u.rol or '').capitalize()
            if rol_cap == 'Alumno':
                xp_real = xp_por_usuario.get(u.id, 0)
                _, nivel_etiqueta, _ = calcular_nivel_desde_xp(xp_real)
                xp_es_negativo = xp_real < 0
            else:
                xp_real = 0
                nivel_etiqueta = 'Avanzado'
                xp_es_negativo = False

            conteos_act = actividades_por_usuario.get(u.id, {'cursos': 0, 'talleres': 0, 'foros': 0})

            directorio.append({
                "usuario_id": u.id,
                "inicial": u.nombre_completo[0].upper() if u.nombre_completo else "?",
                "nombre_completo": u.nombre_completo,
                "email": u.email,
                "rol": u.rol,
                "numero_control": numero_control or "Sin ID",
                "activo": u.is_active,
                "es_superadmin": u.is_superuser,
                "perfil_completado": numero_control is not None,
                # Ficha detallada para el menú de los tres puntos (...)
                "detalles_perfil": info_personal,
                "resumen_actividades": {
                    "xp_total": xp_real,
                    "xp_es_negativo": xp_es_negativo,
                    "nivel": nivel_etiqueta,
                    "total_macro_eventos": macros_por_usuario.get(u.id, 0),
                    "total_cursos": conteos_act['cursos'],
                    "total_talleres": conteos_act['talleres'],
                    "total_foros": conteos_act['foros'],
                    "total_exposiciones": conteos_act['foros'],
                }
            })

        return Response({
            "admin_actual": request.user.nombre_completo,
            "metricas": metricas,
            "usuarios": directorio
        }, status=status.HTTP_200_OK)

class SuperAdminUsuarioDetailView(APIView):
    permission_classes = [IsAuthenticated, EsSuperAdmin]

    def patch(self, request, usuario_id):
        # Otorga o revoca permisos de Super Admin desde el menú de tres puntos (...)
        serializer = SuperAdminPrivilegioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        nuevo_estado = serializer.validated_data['es_superadmin']

        if request.user.id == usuario_id and not nuevo_estado:
            return Response(
                {"error": "Por seguridad, no puedes revocar tu propio permiso de Super Admin."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            usuario_objetivo = Usuario.objects.get(id=usuario_id)
        except Usuario.DoesNotExist:
            return Response({"error": "El usuario especificado no existe."}, status=status.HTTP_404_NOT_FOUND)

        if nuevo_estado and (usuario_objetivo.rol or '').capitalize() == 'Externo':
            return Response(
                {"error": "No se puede otorgar permisos de Super Admin a usuarios con rol Externo. Solo Instructores y Alumnos."},
                status=status.HTTP_400_BAD_REQUEST
            )

        usuario_objetivo.is_superuser = nuevo_estado
        usuario_objetivo.save()

        accion = "otorgado" if nuevo_estado else "revocado"
        return Response({
            "mensaje": f"Se ha {accion} el permiso de Super Admin a {usuario_objetivo.nombre_completo}.",
            "usuario_id": usuario_objetivo.id,
            "es_superadmin": usuario_objetivo.is_superuser
        }, status=status.HTTP_200_OK)

    def delete(self, request, usuario_id):
        # Desactivación lógica por Super Admin (sin borrado físico ni anonimización).
        if request.user.id == usuario_id:
            return Response(
                {"error": "No puedes desactivar tu propia cuenta de Super Admin desde este panel."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            usuario_objetivo = Usuario.objects.get(id=usuario_id)
        except Usuario.DoesNotExist:
            return Response({"error": "El usuario especificado no existe."}, status=status.HTTP_404_NOT_FOUND)

        if not usuario_objetivo.is_active:
            return Response(
                {"error": "Esta cuenta ya se encuentra desactivada."},
                status=status.HTTP_400_BAD_REQUEST
            )

        usuario_objetivo.is_active = False
        usuario_objetivo.save(update_fields=['is_active'])

        return Response(
            {
                "mensaje": f"La cuenta de {usuario_objetivo.nombre_completo} ({usuario_objetivo.email}) fue desactivada correctamente.",
                "usuario_id": usuario_objetivo.id,
                "activo": usuario_objetivo.is_active,
            },
            status=status.HTTP_200_OK
        )

class ExternoIntegrarseView(APIView):
    """
    Permite a un usuario Externo en estado 'invitado_integracion'
    confirmar su incorporación definitiva a Comunidad UNIX ('integrado').
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if (request.user.rol or '').capitalize() != 'Externo':
            return Response(
                {"error": "Esta acción es exclusiva para usuarios con rol Externo."},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            externo = Externo.objects.get(usuario=request.user)
        except Externo.DoesNotExist:
            return Response({"error": "Perfil de externo no encontrado."}, status=status.HTTP_404_NOT_FOUND)

        if externo.estado_integracion == 'integrado':
            payload = obtener_estado_externo_payload(externo)
            return Response(
                {"mensaje": "Tu cuenta ya se encuentra integrada a Comunidad UNIX.", **payload},
                status=status.HTTP_200_OK
            )

        if externo.estado_integracion != 'invitado_integracion':
            return Response(
                {
                    "error": "Aún no puedes integrarte al catálogo completo; primero debes concluir tu actividad asignada.",
                    "codigo": "externo_pendiente_de_actividad",
                    **obtener_estado_externo_payload(externo),
                },
                status=status.HTTP_403_FORBIDDEN
            )

        externo.estado_integracion = 'integrado'
        externo.save(update_fields=['estado_integracion'])
        payload = obtener_estado_externo_payload(externo)
        return Response(
            {"mensaje": "¡Bienvenido oficialmente a Comunidad UNIX!", **payload},
            status=status.HTTP_200_OK
        )