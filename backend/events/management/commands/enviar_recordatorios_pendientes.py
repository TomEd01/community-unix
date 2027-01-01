from django.core.management.base import BaseCommand

from events.servicios_recordatorios import generar_recordatorios_pendientes


class Command(BaseCommand):
    help = (
        "Genera de forma idempotente recordatorios internos para Eventos Padre (24 h antes) "
        "y Talleres/Foros (1 h antes para asistentes activos y expositores aprobados)."
    )

    def handle(self, *args, **options):
        resumen = generar_recordatorios_pendientes()
        self.stdout.write(
            self.style.SUCCESS(
                "Recordatorios procesados: "
                f"eventos={resumen['eventos_procesados']}, "
                f"actividades={resumen['actividades_procesadas']}, "
                f"notificaciones_creadas={resumen['notificaciones_creadas']}."
            )
        )