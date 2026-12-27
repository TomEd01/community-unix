from django.urls import path
from .views import (
    SuperAdminCatalogosEventoView,
    SuperAdminMacroEventosView,
    SuperAdminMacroEventoDetailView,
    SuperAdminActividadesView,
    SuperAdminActividadDetailView,
    CatalogoMacroEventosView,
    DetalleMacroEventoPublicoView,
    CatalogoActividadesView,
    DetalleActividadPublicaView,
    PostularExpositorView,
    MisSolicitudesExpositorView,
    GestionSolicitudesActividadView,
    RevisarSolicitudExpositorView,
    AsignarExpositorManualView,
    BuscarCandidatosExpositorView,
    ActividadInvitacionesView,
    RevocarInvitacionExpositorView,
    InvitacionExpositorTokenView,
    AceptarInvitacionPorTokenView,
    MisInvitacionesExpositorView,
    AceptarInvitacionPorIdView,
    MisFoliosView,
    VerificarFolioView,
    InscribirMacroEventoView,
    OpcionesListaActividadView,
    InscribirActividadView,
    CambiarListaInscripcionView,
    CancelarInscripcionActividadView,
    MisInscripcionesView,
    CheckinPinView,
    CheckinGpsView,
    ListasAsistenciaActividadView,
    MisExposicionesView,
    CorregirAsistenciaView,
    HistorialCorreccionesAsistenciaView,
    SuperAdminReversionXPView,
    MisNotificacionesView,
    MarcarNotificacionLeidaView,
    MarcarTodasNotificacionesLeidasView,
    MiHistorialXPView,
)

urlpatterns = [
    # CRUD de Super Admin para Eventos, Actividades y Catálogos
    path('superadmin/eventos/catalogos/', SuperAdminCatalogosEventoView.as_view(), name='superadmin-eventos-catalogos'),
    path('superadmin/macro-eventos/', SuperAdminMacroEventosView.as_view(), name='superadmin-macro-eventos'),
    path('superadmin/macro-eventos/<uuid:macro_evento_id>/', SuperAdminMacroEventoDetailView.as_view(), name='superadmin-macro-evento-detail'),
    path('superadmin/actividades/', SuperAdminActividadesView.as_view(), name='superadmin-actividades'),
    path('superadmin/actividades/<uuid:actividad_id>/', SuperAdminActividadDetailView.as_view(), name='superadmin-actividad-detail'),

    # Catálogo Público y Visibilidad por Rol
    path('eventos/', CatalogoMacroEventosView.as_view(), name='catalogo-macro-eventos'),
    path('eventos/<uuid:macro_evento_id>/', DetalleMacroEventoPublicoView.as_view(), name='detalle-macro-evento'),
    path('actividades/', CatalogoActividadesView.as_view(), name='catalogo-actividades'),
    path('actividades/<uuid:actividad_id>/', DetalleActividadPublicaView.as_view(), name='detalle-actividad'),

    # Postulación y Gestión de Solicitudes de Expositor
    path('actividades/<uuid:actividad_id>/postularse/', PostularExpositorView.as_view(), name='postular-expositor'),
    path('mis-solicitudes/', MisSolicitudesExpositorView.as_view(), name='mis-solicitudes-expositor'),
    path('actividades/<uuid:actividad_id>/solicitudes/', GestionSolicitudesActividadView.as_view(), name='gestion-solicitudes-actividad'),
    path('solicitudes/<uuid:solicitud_id>/revisar/', RevisarSolicitudExpositorView.as_view(), name='revisar-solicitud-expositor'),
    path('actividades/<uuid:actividad_id>/expositores/', AsignarExpositorManualView.as_view(), name='asignar-expositor-manual'),

    # Buscador de candidatos e invitaciones de un solo uso para Externos
    path('actividades/<uuid:actividad_id>/candidatos-expositor/', BuscarCandidatosExpositorView.as_view(), name='buscar-candidatos-expositor'),
    path('actividades/<uuid:actividad_id>/invitaciones/', ActividadInvitacionesView.as_view(), name='actividad-invitaciones'),
    path('mis-invitaciones/', MisInvitacionesExpositorView.as_view(), name='mis-invitaciones-expositor'),
    path('invitaciones-expositor/id/<uuid:invitacion_id>/revocar/', RevocarInvitacionExpositorView.as_view(), name='revocar-invitacion-expositor'),
    path('invitaciones-expositor/id/<uuid:invitacion_id>/aceptar/', AceptarInvitacionPorIdView.as_view(), name='aceptar-invitacion-por-id'),
    path('invitaciones-expositor/<str:token>/', InvitacionExpositorTokenView.as_view(), name='consultar-invitacion-token'),
    path('invitaciones-expositor/<str:token>/aceptar/', AceptarInvitacionPorTokenView.as_view(), name='aceptar-invitacion-token'),

    # Folios y Verificador (BE-07)
    path('mis-folios/', MisFoliosView.as_view(), name='mis-folios'),
    path('folios/verificar/<str:codigo>/', VerificarFolioView.as_view(), name='verificar-folio'),

    # Inscripciones, Selector de Listas y Cancelación (BE-06)
    path('eventos/<uuid:macro_evento_id>/inscribirse/', InscribirMacroEventoView.as_view(), name='inscribir-macro-evento'),
    path('actividades/<uuid:actividad_id>/opciones-lista/', OpcionesListaActividadView.as_view(), name='opciones-lista-actividad'),
    path('actividades/<uuid:actividad_id>/inscribirse/', InscribirActividadView.as_view(), name='inscribir-actividad'),
    path('actividades/<uuid:actividad_id>/mi-inscripcion/lista/', CambiarListaInscripcionView.as_view(), name='cambiar-lista-inscripcion'),
    path('actividades/<uuid:actividad_id>/cancelar-inscripcion/', CancelarInscripcionActividadView.as_view(), name='cancelar-inscripcion-actividad'),
    path('mis-inscripciones/', MisInscripcionesView.as_view(), name='mis-inscripciones'),

    # Check-in Presencial: PIN + GPS (BE-08)
    path('actividades/<uuid:actividad_id>/checkin/pin/', CheckinPinView.as_view(), name='checkin-pin'),
    path('actividades/<uuid:actividad_id>/checkin/gps/', CheckinGpsView.as_view(), name='checkin-gps'),

    # Listas de Asistencia, Corrección Manual, Exposiciones, XP y Notificaciones (BE-09)
    path('actividades/<uuid:actividad_id>/listas-asistencia/', ListasAsistenciaActividadView.as_view(), name='listas-asistencia-actividad'),
    path('mis-exposiciones/', MisExposicionesView.as_view(), name='mis-exposiciones'),
    path('asistencias/<uuid:asistencia_id>/corregir/', CorregirAsistenciaView.as_view(), name='corregir-asistencia'),
    path('asistencias/<uuid:asistencia_id>/correcciones/', HistorialCorreccionesAsistenciaView.as_view(), name='historial-correcciones-asistencia'),
    path('superadmin/xp/reversion/', SuperAdminReversionXPView.as_view(), name='superadmin-xp-reversion'),
    path('notificaciones/', MisNotificacionesView.as_view(), name='mis-notificaciones'),
    path('notificaciones/leer-todas/', MarcarTodasNotificacionesLeidasView.as_view(), name='marcar-todas-notificaciones-leidas'),
    path('notificaciones/<uuid:notificacion_id>/leer/', MarcarNotificacionLeidaView.as_view(), name='marcar-notificacion-leida'),
    path('mi-historial-xp/', MiHistorialXPView.as_view(), name='mi-historial-xp'),

    
]