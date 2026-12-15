from django.urls import path
from .views import GoogleLoginView, CompletarPerfilView, MiPerfilView, InstructorHorariosView, InstructorHorarioDetailView, CatalogoProfesoresView, MiVinculoAlumnoView, SuperAdminDashboardView, SuperAdminUsuarioDetailView, RenovarTokenView, ExternoIntegrarseView

urlpatterns = [
    # Django exige que las vistas basadas en clases usen el método .as_view() al final.
    path('google/', GoogleLoginView.as_view(), name='google_login'),
    path('token/refresh/', RenovarTokenView.as_view(), name='token_refresh'),
    path('completar_perfil/', CompletarPerfilView.as_view(), name='completar_perfil'),
    path('perfil/me/', MiPerfilView.as_view(), name='mi_perfil'),

    # Rutas para la Vista del Instructor
    path('instructor/horarios/', InstructorHorariosView.as_view(), name='instructor-horarios'),
    path('instructor/horarios/<int:horario_id>/', InstructorHorarioDetailView.as_view(), name='instructor-horario-eliminar'),
    
    # Rutas para la Vista del Alumno
    path('alumno/profesores/', CatalogoProfesoresView.as_view(), name='catalogo-profesores'),
    path('alumno/mi-vinculo/', MiVinculoAlumnoView.as_view(), name='alumno-mi-vinculo'),
    
    # Ruta para confirmación de integración de Externo
    path('externo/integrarse/', ExternoIntegrarseView.as_view(), name='externo-integrarse'),
    
    # Rutas para la Vista de Super Admin
    path('superadmin/dashboard/', SuperAdminDashboardView.as_view(), name='superadmin-dashboard'),
    path('superadmin/usuarios/<int:usuario_id>/', SuperAdminUsuarioDetailView.as_view(), name='superadmin-gestionar-usuario'),
]