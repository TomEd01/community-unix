import secrets, string
from django.contrib.auth.models import BaseUserManager, AbstractBaseUser, PermissionsMixin
from django.db import models, IntegrityError, transaction
# Create your models here.
class ManejadorUsuario(BaseUserManager):
    def create_user(self, email, nombre_completo, password=None):
        if not email:
            raise ValueError('El usuario debe tener un correo electrónico')
        
        email = self.normalize_email(email)
        user = self.model(email=email, nombre_completo=nombre_completo)
        
        # Encripta la contraseña de forma segura
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, nombre_completo, password=None):
        user = self.create_user(
            email=email,
            password=password,
            nombre_completo=nombre_completo,
        )
        # Otorga permisos de administración
        user.is_staff = True
        user.is_superuser = True
        user.save(using=self._db)
        return user

class Usuario(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    nombre_completo = models.CharField(max_length=255)
    rol = models.CharField(max_length=50)
    
    # Permisos básicos requeridos por Django
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    
    # Inyectamos el Custom Manager
    objects = ManejadorUsuario()
    
    # Sintaxis de las variables de configuración
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nombre_completo']

    def __str__(self):
        return self.email

class Alumno(models.Model):
    # CASCADE para evitar registros fantasma
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE)
    numero_control = models.CharField(max_length=20, unique=True)
    # Por defecto, asumimos que son del instituto local
    procedencia = models.CharField(max_length=100, default='itc')
    TURNO_CHOICES = [
        ('am', 'AM (05:00 - 14:00)'),
        ('pm', 'PM (14:00 - 22:00)'),
        ('mixto', 'Mixto (05:00 - 22:00)'),
        ('no_definido', 'No definido'),
    ]
    turno = models.CharField(max_length=20, choices=TURNO_CHOICES, default='no_definido')

class Instructor(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE)
    numero_control = models.CharField(max_length=20, unique=True)
    departamento = models.CharField(max_length=100)
    especialidad = models.CharField(max_length=100)
    grado_academico = models.CharField(max_length=50)
    procedencia = models.CharField(max_length=100, default='itc')

class Externo(models.Model):
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE)
    numero_control = models.CharField(max_length=12, unique=True, blank=True, editable=False)
    tipo_experiencia = models.CharField(max_length=50, default='Experiencia propia')
    organizacion = models.CharField(max_length=100)
    ESTADO_INTEGRACION_CHOICES = [
        ('en_espera_asignacion', 'En espera de asignación'),
        ('asignado', 'Asignado'),
        ('invitado_integracion', 'Invitación a integrarse'),
        ('integrado', 'Integrado'),
    ]
    estado_integracion = models.CharField(
        max_length=30,
        choices=ESTADO_INTEGRACION_CHOICES,
        default='en_espera_asignacion',
    )

    @staticmethod
    def generar_numero_control():
        # Genera 8 dígitos numéricos aleatorios (ej. "04928173")
        digitos = "".join(secrets.choice(string.digits) for _ in range(10))
        return f"U{digitos}"
    # Sobrescribimos el método save para autogenerar el ID del externo
    def save(self, *args, **kwargs):
        if not self.numero_control:
        # Intentamos guardar hasta encontrar un número disponible
            while True:
                nuevo_codigo = self.generar_numero_control()
                # Verifico de manera rápida en la base de datos
                if not Externo.objects.filter(numero_control=nuevo_codigo).exists():
                    self.numero_control = nuevo_codigo
                    try:
                        # Protección contra condición de carrera (race condition)
                        with transaction.atomic():
                            super().save(*args, **kwargs)
                        break  # Se guardó con éxito, salimos del bucle
                    except IntegrityError:
                        # Si otro proceso ganó el mismo número en ese instante, repite el ciclo
                        self.numero_control = None
                        continue
        else:
            super().save(*args, **kwargs)

class HorarioClase(models.Model):
    # Relaciono el bloque de clase con el Instructor; si el instructor borra su cuenta, se limpian sus horarios
    instructor = models.ForeignKey(
        Instructor, 
        on_delete=models.CASCADE, 
        related_name='horarios'
    )
    # Exijo tanto la materia como el horario para evitar confusiones cuando imparten dos grupos a la misma hora
    materia = models.CharField(max_length=120)
    horario = models.CharField(max_length=80)  # Ej. "7:00 am - 9:00 am"
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Evito que el mismo profesor duplique por error la misma materia en el mismo horario
        unique_together = ('instructor', 'materia', 'horario')

    def __str__(self):
        return f"{self.instructor.usuario.nombre_completo} - {self.horario} ({self.materia})"

class VinculoAlumno(models.Model):
    # Uso OneToOneField para asegurar que cada alumno solo esté vinculado a un profesor/horario a la vez
    alumno = models.OneToOneField(
        Alumno, 
        on_delete=models.CASCADE, 
        related_name='vinculo'
    )
    # Uso SET_NULL: si el profesor borra su horario al acabar el semestre, el vínculo queda en NULL sin romper la cuenta del alumno
    horario_clase = models.ForeignKey(
        HorarioClase, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='alumnos_vinculados'
    )
    # Guardo un respaldo en texto de cuál era el horario/profe por si el profesor lo elimina después
    respaldo_horario = models.CharField(max_length=255, blank=True, default='')
    actualizado_en = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.alumno.numero_control} -> {self.respaldo_horario}"