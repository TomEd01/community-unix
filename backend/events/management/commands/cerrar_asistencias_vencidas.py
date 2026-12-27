from django.core.management.base import BaseCommand

from events.servicios_cierre import cerrar_todas_asistencias_vencidas

class Command(BaseCommand):
    help = (
        "Cierra de forma idempotente las listas de asistencia de Talleres y Foros "
        "cuya ventana de +24 horas tras fecha_fin ya venció, acreditando XP y aplicando penalizaciones."
    )

    def handle(self, *args, **options):
        resultados = cerrar_todas_asistencias_vencidas()
        if not resultados:
            self.stdout.write(self.style.SUCCESS("No hay actividades pendientes de cierre +24 h."))
            return

        for r in resultados:
            self.stdout.write(
                f"- {r['titulo']} ({r['actividad_id']}): "
                f"ausentes={r['marcadas_ausentes']}, "
                f"xp_acreditados={r['xp_acreditados']}, "
                f"penalizaciones={r['penalizaciones_aplicadas']}"
            )

        self.stdout.write(
            self.style.SUCCESS(f"Cierre completado: {len(resultados)} actividad(es) procesada(s).")
        )