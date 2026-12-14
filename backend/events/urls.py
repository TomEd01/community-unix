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
    AsignarExpositorManualView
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
]