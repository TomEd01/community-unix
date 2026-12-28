# Comunidad UNIX ITC

## Product Requirements Document (PRD)

**Versión:** 2.0 — Consolidación funcional  
**Fecha de consolidación:** 5 de diciembre de 2026  
**Estado del documento:** Borrador maestro para revisión del equipo  
**Producto:** Plataforma de gestión de comunidad, eventos, actividades académicas y reconocimiento de participación  
**Stack de referencia:** Django 5.2+, Flutter y PostgreSQL  
**Responsable de producto y decisiones funcionales:** Tomas (líder de Backend)  
**Equipo de trabajo:** Tomas (Backend), Fiscal (Base de datos), Fish (Flutter)

> **Nota de lectura:** Este PRD reúne las decisiones funcionales confirmadas durante las conversaciones de diseño y los antecedentes disponibles del proyecto. No certifica que todas las funciones estén implementadas. La funcionalidad existente deberá contrastarse posteriormente con código, base de datos, pruebas y evidencia del equipo. Las reglas pendientes se identifican expresamente y no deben resolverse por suposición durante el desarrollo.

---

## Control de decisiones y lectura del documento

Para evitar que una idea termine convertida accidentalmente en requisito, se utilizan estas etiquetas:

| Etiqueta | Significado |
|---|---|
| **Confirmado** | Decisión expresamente aceptada por el responsable del producto. |
| **Recomendación aceptada** | Propuesta del análisis que el responsable confirmó. Se trata como regla aprobada. |
| **Pendiente** | Hace falta definir el comportamiento o validar una excepción. No debe cerrarse unilateralmente durante el desarrollo. |
| **Existente en producción (reportado)** | El responsable informó que la función ya está desplegada. Debe verificarse con el equipo y el entorno real. |
| **Observado en respaldo** | El dato aparece en el PRD anterior o en el respaldo SQL disponible. No demuestra por sí solo el estado actual de producción. |

### Prioridad de las fuentes

Cuando dos fuentes se contradigan, se aplicará el siguiente orden:

1. Decisiones más recientes confirmadas expresamente por el responsable del producto.
2. Este PRD y su registro de decisiones, una vez revisados por el equipo.
3. Documentación anterior del proyecto, únicamente cuando no haya sido reemplazada.
4. Esquemas, código y recursos técnicos, como evidencia de lo que está implementado, no como autoridad para cambiar una regla funcional.

Si el equipo encuentra una contradicción real, deberá documentarla y solicitar una decisión antes de modificar el comportamiento.

---

# 1. Resumen ejecutivo

Comunidad UNIX ITC es una plataforma para organizar la participación de alumnos, instructores y miembros externos en actividades académicas y eventos del Tecnológico. Busca reunir en un solo lugar la publicación de actividades, las inscripciones, la vinculación académica, el seguimiento de asistencia, los cursos asíncronos, la gamificación mediante XP, los folios verificables y el reconocimiento de alumnos que participan como expositores.

La plataforma utiliza una estructura jerárquica: un **evento padre** puede agrupar distintas **actividades hijas**, como cursos, talleres y foros. El evento padre tiene su propia inscripción y genera un folio verificable de inscripción/participación, sin listas generales de asistencia ni geocerca.

La administración del contenido final permanece centralizada en Super Admin. Los instructores proponen actividades y coordinan sus detalles fuera del CMS mediante correo electrónico. Los expositores pueden postularse a actividades que acepten solicitudes y, una vez aprobados, reciben permisos limitados para apoyar en el registro general de asistencia.

La gamificación no se limita a entregar puntos por entrar a una actividad. La plataforma conserva un historial de XP, reconoce la participación efectiva y permite penalizaciones controladas. Los folios sirven para acreditar inscripción, asistencia, finalización o logros especiales sin sustituir los trámites físicos del instituto.

## 1.1 Problema que busca resolver

La comunidad necesita una forma sencilla de organizar actividades académicas y reconocer la participación de sus miembros. Los procesos aislados, las listas manuales y la evidencia difícil de verificar complican el seguimiento de quién se inscribió, quién participó, quién impartió una exposición y qué reconocimiento le corresponde.

Comunidad UNIX busca resolver esa necesidad con:

- Un catálogo centralizado de eventos y actividades.
- Inscripciones y cupos controlados.
- Vinculación académica de alumnos con sus instructores y horarios.
- Validación de asistencia automática y corrección manual auditada.
- Cursos asíncronos organizados por bloques y contenido.
- Registro histórico de XP y folios verificables.
- Convocatorias para que alumnos y externos puedan postularse como expositores.
- Reconocimiento de alumnos que hayan impartido cinco exposiciones mediante un folio para iniciar su trámite físico de crédito complementario.

## 1.2 Visión

Crear un espacio institucional donde aprender, asistir, proponer, impartir y colaborar tenga seguimiento y reconocimiento. La plataforma debe facilitar la organización para los instructores y administradores, reducir la incertidumbre sobre la asistencia y ofrecer a los alumnos evidencia verificable de su participación.

---

# 2. Objetivos del producto

## 2.1 Objetivos principales

1. Centralizar la publicación, consulta y administración de eventos y actividades académicas.
2. Facilitar que los alumnos encuentren actividades, reserven un lugar y conserven evidencia verificable de su inscripción y participación.
3. Mantener la relación académica alumno–instructor–clase–horario sin perder el contexto histórico de cada inscripción.
4. Reducir errores de asistencia mediante PIN, geolocalización y corrección manual con permisos definidos.
5. Dar seguimiento a cursos asíncronos y acreditar su finalización de acuerdo con el avance del contenido obligatorio.
6. Reconocer la participación mediante XP, niveles, folios y un historial de movimientos.
7. Permitir que alumnos y externos se postulen como expositores en actividades concretas.
8. Mantener un proceso administrativo sencillo y trazable, sin intentar automatizar trámites institucionales que siguen siendo físicos.

## 2.2 Principios de diseño funcional

- **Una inscripción, varias vistas:** las listas por instructor, horario o lista general deben consultar los mismos registros; no deben crear inscripciones duplicadas.
- **Inscripción no significa asistencia:** reservar un lugar, participar y acreditar asistencia son conceptos distintos.
- **Historial antes que borrado:** las cancelaciones y correcciones deben conservar evidencia administrativa. No se deben eliminar físicamente registros históricos por conveniencia de interfaz.
- **Permisos por responsabilidad:** poder consultar una lista no significa tener permiso para corregirla.
- **Separación de vínculos:** el instructor académico actual del alumno no necesariamente es quien organiza o invita a una actividad.
- **Automatización con salida humana:** cuando una validación automática falla, debe existir una alternativa manual autorizada y auditable.
- **Administración centralizada:** el contenido final de eventos y actividades queda bajo control de Super Admin.
- **Reconocimiento verificable:** XP y folios deben apoyarse en registros trazables, no únicamente en valores sobrescritos.

---

# 3. Alcance del producto

## 3.1 Incluido en el alcance

- Registro, autenticación y perfiles de miembros.
- Roles de alumno, instructor, externo y Super Admin.
- Vinculación académica en «Mis clases».
- Eventos padre y actividades hijas.
- Estados de publicación, reclutamiento, finalización y cancelación.
- Propuestas de actividades por correo electrónico.
- Inscripción, reservación y control de cupos.
- Convocatorias y solicitudes de expositores.
- Asistencia de talleres y foros mediante PIN, geolocalización y checklist.
- Seguimiento automático del contenido de cursos.
- XP, penalizaciones y niveles.
- Folios de inscripción, participación y logro de cinco exposiciones.
- Verificación de folios.
- Notificaciones internas consultadas bajo demanda, sin necesidad de tiempo real.
- Paneles diferenciados por rol y responsabilidad.

## 3.2 Fuera de alcance de esta etapa

- Foro social o tablero de discusión entre miembros. El tipo de actividad «Foro» sí existe como actividad académica; lo excluido es una red social o módulo de debate comunitario.
- CMS público para que los instructores creen o editen directamente el contenido final.
- Automatización completa de la aprobación institucional de créditos.
- Generación de documentos PDF complejos como requisito del flujo principal; el folio se consulta en pantalla.
- Escaneo QR o uso de cámara como mecanismo de asistencia.
- Motor para ejecutar o evaluar código fuente de alumnos.
- Integración automática con Moodle para consultar calificaciones o resultados de evaluaciones externas.
- Comunicación en tiempo real tipo chat o WebSockets para las notificaciones.
- Sustitución de Moodle como plataforma de evaluación de los instructores.
- Subida física y almacenamiento de archivos pesados o imágenes de portada en el servidor (las portadas y recursos de curso se gestionan únicamente mediante enlaces URL).

---

# 4. Actores, roles y responsabilidades

## 4.1 Alumno

Es el miembro principal de la comunidad académica.

Puede:

- Consultar eventos y actividades visibles para su rol.
- Reservar su lugar en eventos padre y actividades hijas.
- Consultar sus folios, XP, nivel e historial.
- Vincularse con un instructor y una clase/horario desde «Mis clases».
- Cambiar o retirar su vínculo académico actual conforme a las reglas de semestre.
- Participar por cuenta propia cuando no tenga una vinculación académica aplicable.
- Validar su asistencia con los mecanismos disponibles.
- Solicitar corrección de una incidencia acercándose a un instructor autorizado.
- Postularse como expositor para una actividad que acepte solicitudes.
- Consultar el estado de sus solicitudes y las notificaciones recibidas.

No puede:

- Corregir su propia asistencia.
- Modificar el contenido de actividades.
- Consultar listas de alumnos que no necesita para sus funciones.
- Eliminar una asistencia ya confirmada unilateralmente.
- Acceder a borradores cuyo contenido no esté autorizado para su rol.

## 4.2 Instructor

Tiene dos contextos diferentes dentro de la plataforma:

1. **Instructor académico:** mantiene clases, horarios y vínculos con alumnos.
2. **Responsable de actividad:** organiza o imparte una actividad concreta y recibe permisos operativos sobre ella.

Puede:

- Registrar y administrar sus clases y horarios en «Mis clases».
- Consultar los alumnos vinculados a cada clase.
- Consultar las actividades de las que es responsable.
- Visualizar información general del evento padre cuando tiene esa responsabilidad.
- Corregir incidencias de asistencia de acuerdo con sus permisos.
- Consultar postulaciones de expositores y aprobar o rechazar cuando tenga autorización.
- Proponer una actividad por correo electrónico mediante la acción disponible en la plataforma.

No puede:

- Editar libremente el contenido final publicado mediante un CMS.
- Corregir listas específicas de alumnos vinculados a otro instructor.
- Utilizar el permiso de consulta general para alterar registros fuera de su responsabilidad.

## 4.3 Externo

Es una persona que se registra para acercarse a la comunidad. Su cuenta conserva la identificación de externo.

Reglas conocidas:

- El externo puede ser asignado o invitado a una actividad según el proceso definido por la administración.
- Una vez integrado a la comunidad, puede consultar el catálogo completo sin tener que seguir la progresión de dificultad/XP que se utiliza para alumnos.
- Puede postularse como expositor y ser aprobado para una actividad.
- No recibe las penalizaciones de alumno de -195 XP.

El flujo completo de alta, asignación inicial e integración deberá contrastarse con la implementación actual.

## 4.4 Expositor (privilegio temporal por actividad)

Expositor no es un rol permanente. Es un privilegio que puede asignarse a un alumno o externo para una actividad específica.

Puede:

- Consultar la información necesaria de la actividad en la que fue aprobado.
- Consultar el PIN de asistencia de esa actividad.
- Apoyar exclusivamente en la lista general de asistencia de esa actividad.
- Consultar los datos mínimos necesarios de participantes para esa función: nombre y número de control cuando corresponda.
- Conservar de forma permanente únicamente su propio historial personal en solo lectura después de cerrar la ventana de +24 horas (título de la actividad, evento padre si aplica, tipo, fechas, rol `Expositor`, estado final y si acreditó para el conteo de 5 exposiciones), perdiendo automáticamente todo permiso operativo, el acceso al PIN y cualquier dato personal de otros participantes.

No puede:

- Editar el contenido final de la actividad.
- Consultar o corregir listas específicas de instructores y horarios.
- Consultar información personal que no necesite para su función.
- Obtener permisos generales de instructor.

Puede haber más de un expositor en una actividad.

## 4.5 Super Admin

Tiene el control administrativo del producto.

Puede:

- Crear, editar, publicar, finalizar y cancelar eventos y actividades.
- Definir cupos, fechas, horarios, ubicación informativa del evento padre, ubicaciones/geocercas de actividades presenciales y portadas opcionales por URL.
- Registrar a los responsables de cada actividad.
- Acordar por correo con los instructores los XP de actividades independientes.
- Administrar solicitudes y asignaciones de expositores.
- Consultar y corregir información con permisos administrativos.
- Consultar folios, movimientos de XP y registros de auditoría.
- Gestionar notificaciones administrativas.

---

# 5. Conceptos principales y modelo de dominio

## 5.1 Evento padre

Es el contenedor principal de un evento institucional, por ejemplo, «Semana de Ingeniería». Agrupa actividades hijas y tiene:

- Título, descripción y portada opcional por URL.
- Fecha y hora de inicio y finalización (días reales de ejecución).
- Ubicación general meramente informativa (sin geocerca ni validación GPS).
- Dificultad informativa (no bloquea inscripción ni se hereda a actividades hijas).
- Estado del evento (`Borrador`, `Reclutando`, `Publicado`, `Finalizado`, `Cancelado`).
- Responsable(s) administrativos.
- Inscripciones generales y folios verificables de evento padre (sin XP global ni listas de asistencia general).

La ubicación del evento padre no se hereda automáticamente a sus actividades hijas.

## 5.2 Actividad hija

Es una actividad individual dentro de un evento padre o independiente. Los tipos funcionales contemplados son:

- Curso.
- Taller.
- Foro.

Las actividades hijas tienen datos propios: responsable(s), fechas, cupo, ubicación, geocerca cuando aplique, portada opcional por URL, XP individual, dificultad propia, contenido, estado, inscripciones, asistencia y folios.


> Los tipos oficiales de actividad en Comunidad UNIX ITC son tres: **Curso**, **Taller** y **Foro**. La denominación `Exposición` corresponde únicamente a un nombre histórico anterior de **Foro** y no representa un tipo independiente ni reglas distintas.

## 5.3 Responsable, instructor académico e invitador

Son relaciones diferentes y no deben mezclarse:

- **Instructor académico:** profesor con quien el alumno está vinculado en una materia y horario.
- **Responsable de actividad:** persona autorizada para organizar o supervisar una actividad.
- **Invitador / promotor:** persona que invitó o canalizó al alumno a participar en esa actividad, cuando sea distinto del responsable.

La inscripción debe conservar el contexto académico del alumno al momento de reservar, incluso si participa en una actividad organizada por otro instructor. El alumno no debe perder ni cambiar automáticamente su vínculo académico por inscribirse a una actividad ajena.

La opción de participación sin vínculo académico se mostrará con un texto amigable, provisionalmente: **«Participo por cuenta propia»**.

## 5.4 Inscripción, participación y asistencia

- **Reservación:** aparta un cupo antes de que inicie la actividad.
- **Inscripción activa:** estado que toma la reservación cuando llega la fecha y hora establecidas, según el tipo de actividad.
- **Participando:** para el evento padre, estado del alumno que se activa al llegar la fecha y hora programadas. No demuestra por sí solo que la persona se haya presentado físicamente.
- **Asistencia confirmada:** evidencia de que el alumno cumplió la validación automática o recibió una confirmación manual autorizada.
- **Finalización:** cumplimiento de los requisitos de la actividad o curso.

Estos conceptos deben representarse de forma independiente para evitar que un folio de inscripción se interprete como comprobante de asistencia.

---

# 6. Requisitos funcionales

## 6.1 Identidad, autenticación y perfil

**FR-001 — Registro y autenticación**  
La plataforma permitirá el registro e inicio de sesión mediante el mecanismo de identidad implementado en el proyecto. El contexto actual identifica Google OAuth y JWT como base de referencia. El proveedor definitivo y su configuración deberán verificarse con el Backend; el PRD anterior también menciona Microsoft, por lo que no se asumirá que ese proveedor está activo.

**FR-002 — Perfil**  
El perfil deberá conservar la información necesaria para identificar al miembro, su rol, su institución y, cuando aplique, su número de control.

**FR-003 — Identificación única del alumno**  
El número de control será el identificador visible para distinguir alumnos con nombres iguales y para la búsqueda autorizada en procesos de asistencia y verificación.

**FR-004 (Estado de cuenta, baja administrativa y eliminación permanente del usuario):**
  - Las cuentas cuentan con estado activo/inactivo (`is_active`). El **Super Admin** únicamente puede **desactivar** cuentas (`is_active = False`) para impedir el acceso; **no** ejecuta borrados físicos ni anonimizaciones unilaterales sobre cuentas de terceros.
  - Todo usuario conserva en `Mi perfil` la opción **«Eliminar mi cuenta permanentemente»**, sujeta a las siguientes reglas:
    1. **Bloqueo por deuda de XP (solo `Alumno`):** Si un `Alumno` tiene saldo total de XP negativo (`< 0`), **no podrá eliminar su cuenta** hasta regularizar su saldo a `0 XP` o más.
    2. **Sin historial institucional:** Si el usuario nunca ha generado historial (0 inscripciones, asistencias, folios, movimientos de XP, solicitudes ni registros creados), su cuenta y perfil se **eliminan físicamente** por completo.
    3. **Con historial institucional (anonimización irreversible):** Si ya existe historial o folios emitidos, se aplica **borrado lógico con anonimización irreversible** (*cascarón vacío*): se sobrescriben definitivamente sus datos personales identificables (nombre, correo, número de control y datos de perfil), se elimina su vínculo académico vigente y se revoca su acceso (`is_active = False`), conservando intactas las filas históricas institucionales y folios emitidos.

**FR-005 - Unificación de rol _Instructor_**  
El rol canónico para docentes es Instructor. Cualquier referencia previa a Maestro se considera sinónimo de Instructor y no constituye un rol independiente.

**FR-006 - Campo _turno_ en el perfil de alumno**  
Durante el proceso de completar perfil y en la edición de Mi perfil, el rol Alumno contará con el campo turno con cuatro opciones: AM (05:00 a 14:00), PM (14:00 a 22:00), Mixto (05:00 a 22:00) y No definido.

**FR-007 -Migración inicial y cambio de turno**  
Todos los alumnos registrados previamente en producción se inicializarán con `turno = No definido` y podrán actualizarlo en `Mi perfil`. Cambiar de turno posteriormente no modifica ni cancela inscripciones o asistencias ya registradas.

> **Excepción acotada para eliminación de cuenta propia (`FR-004`):** La prohibición de borrado físico protege la integridad de eventos, actividades, inscripciones, asistencias, folios, solicitudes, notificaciones y movimientos de XP. Cuando un usuario solicite eliminar su propia cuenta y ya cuente con historial, se aplicará **anonimización irreversible** de sus datos personales sin eliminar ni alterar las filas históricas institucionales.

## 6.2 «Mis clases» y vinculación académica

**FR-010 — Registro de clases del instructor**  
El instructor puede registrar materias y horarios, incluyendo al menos el nombre de la materia y el intervalo horario.

**FR-011 — Evitar duplicidad exacta y permitir horarios cruzados**  
No se permitirá que un instructor registre dos bloques idénticos de la misma `(instructor, materia, horario)`. Sí se permiten horarios cruzados o parcialmente solapados entre distintas materias o grupos del mismo instructor (por ejemplo, materias impartidas a la misma hora en distintos días de la semana), para que cada alumno identifique directamente su materia y horario real.

**FR-012 — Vinculación del alumno**  
El alumno puede buscar un instructor y seleccionar la clase/horario correspondiente.

**FR-013 — Vínculo único actual**  
Un alumno mantiene una sola vinculación académica vigente a la vez. El cambio de profesor o clase reemplaza el vínculo actual, sin duplicar el registro del alumno en listas.

**FR-014 — Desvinculación por cambio de semestre**  
Cuando un instructor elimina un bloque de clase, el alumno no debe quedar con una relación rota. La interfaz deberá mostrar un aviso para que pueda vincularse con otro instructor y horario.

**FR-015 — Fotografía histórica de la vinculación**  
Cada inscripción debe conservar la vinculación académica que el alumno tenía en el momento de inscribirse: instructor, materia y horario o una referencia histórica equivalente. Cambios posteriores de semestre no deben alterar el contexto histórico de inscripciones o folios anteriores.

**FR-016 — Participación por cuenta propia**  
Cuando el alumno no tenga una vinculación aplicable, podrá indicar que participa por cuenta propia. El sistema no debe obligarlo a seleccionar un profesor que no corresponde a su situación.

**FR-017 — Separación entre «Mis clases» y el control de listas de una actividad**  
El vínculo vigente en «Mis clases» corresponde al instructor principal del alumno (`Profesor A`) para consultar su historial y progreso general, y **nunca se reemplaza** al inscribirse a una actividad. Las listas específicas dentro de cada actividad corresponden a los instructores responsables de esa actividad: si `Profesor A` es responsable, el alumno queda asignado automáticamente a su lista específica; si no lo es, el alumno selecciona únicamente para el control de lista de esa actividad el horario de un instructor responsable con quien lleve clase o elige **«Participo por cuenta propia»** (lista general), sin modificar su vínculo en «Mis clases».

**Estado de producción reportado:** «Mis clases» y la vinculación alumno–instructor–clase/horario ya se encuentran en producción, según confirmación del responsable. El perfil detallado del alumno desde el panel del instructor todavía no se considera implementado.

## 6.3 Administración de eventos padre

**FR-020 — Crear evento padre**  
Super Admin podrá registrar título, descripción, portada opcional por URL (sin subida física de archivos), fecha de inicio y fin, ubicación informativa, dificultad informativa y estado inicial del evento.

**FR-021 — Ubicación informativa del Evento Padre**  
El Evento Padre registra su ubicación únicamente con carácter **informativo** (sede o descripción), sin geocerca ni validación GPS.

**FR-022 — Actividades independientes**  
Cada actividad hija tendrá su propia ubicación y geocerca cuando corresponda. No heredará automáticamente la ubicación del evento padre.

**FR-023 — Publicación parcial**  
El evento padre podrá publicarse aunque algunas actividades hijas sigan en borrador. Cada hija conserva su estado y solo las actividades publicadas quedan disponibles para inscripción pública.

**FR-024 — Vista de borrador para instructores**  
Mientras el evento padre está en borrador, los instructores pueden consultar el contenedor general y conocer los bloques/actividades que se están proponiendo. No pueden abrir ni editar el contenido borrador de actividades de otros responsables si no tienen autorización.

**FR-025 — Sugerir actividad**  
En el evento padre en borrador se mostrará una acción para sugerir un tema o contactar a los administradores.

**FR-026 — Vista general de responsables del evento**  
Los responsables del evento padre podrán consultar el avance general, cantidades de inscritos/participantes y estado de las actividades, sin permisos de edición por el simple hecho de ser responsables del contenedor.

**FR-027 — Historial del evento**  
Un evento finalizado o cancelado conservará su historial y será visible según los permisos del miembro.

**FR-028 — Naturaleza principal**  
El Evento Padre actúa como contenedor temático y organizativo de actividades hijas **opcionales**. El Evento Padre **no otorga XP global**; el XP individual y la dificultad obligatoria se configuran en cada actividad hija.

**FR-029 — Visibilidad por turno**  
Un evento padre será visible para un alumno en el catálogo siempre que cuente con al menos una actividad hija visible para el turno del alumno (incluidos los cursos asíncronos, que son visibles para todos los turnos).

**FR-029.1 — Confirmación y cierre selectivo al finalizar Evento Padre:**  
Al seleccionar el estado `Finalizado` para un Evento Padre, el sistema deberá detectar si existen actividades hijas vigentes (`Publicada`, `En curso` o `Reclutando`) o con fecha de finalización futura, y solicitar **confirmación explícita** al Super Admin detallando el impacto antes de aplicar el cambio. Al confirmarse, se aplicará cierre selectivo sin sobrescritura masiva:
  - Hijas en `Finalizada`, `Cancelada` o `Borrador`: **no se modifican**.
  - Hijas en `Reclutando`: pasan a **`Cancelada`** y sus solicitudes pendientes se rechazan automáticamente con notificación (nunca pasan a `Finalizada`).
  - Hijas en `Publicada` o `En curso` (**Cursos**): pasan a **`Finalizada`**, cerrando inscripciones y avances, y disparando el tratamiento de alumnos con curso no concluido (`Por asistir` o `Cursando`: `-195 XP` y registro incompleto en historial), sin afectar a quienes ya alcanzaron `Terminado`.
  - Hijas en `Publicada` o `En curso` (**Talleres y Foros**): pasan a **`Finalizada`** para nuevas inscripciones, pero **conservan intacta la ventana de +24 horas** posteriores a su `fecha_fin` programada para que el instructor realice correcciones o retiros de asistencia.

**Fechas reales de ejecución vs. etapas previas:** Las fechas `fecha_inicio` y `fecha_fin` del Evento Padre representan **únicamente los días reales de ejecución** del evento. Las fases de `Borrador` y `Reclutando` corresponden a etapas operativas previas controladas por el cambio de estado del Super Admin.
- **Alcance exclusivo de `Reclutando` en el Evento Padre:** Mientras el Evento Padre permanece en estado `Reclutando`, los miembros únicamente pueden visualizar qué actividades hijas están reclutando y postularse como expositores (o recibir enlaces de invitación de externos). La reserva general de cupos como asistente se habilita únicamente hasta que el evento pasa a estado `Publicado`.



> Conservar intactos los estados del evento padre: ``Borrador``, ``Reclutando``, ``Publicado``, ``Finalizado`` y ``Cancelado``, así como la prohibición de borrado físico cuando exista historial.  
**Dificultad informativa del Evento Padre:** La dificultad asignada al Evento Padre (`Básico`, `Intermedio`, `Avanzado`) es **únicamente informativa** y **no bloquea** su visibilidad ni la inscripción al contenedor, permitiendo que un evento padre avanzado agrupe una ruta progresiva de actividades hijas básicas, intermedias y avanzadas.

## 6.4 Estado `Reclutando` del evento padre y convocatoria

**FR-030 — Reclutando del evento padre**  
El evento padre tendrá un estado propio `Reclutando`. Al entrar en esta etapa, los miembros podrán consultar el evento y explorar las actividades hijas que estén aceptando postulaciones de expositores.

**FR-031 — Sin solicitud para el evento padre**  
El miembro no necesita completar una solicitud de expositor para acceder a la convocatoria general del evento padre.

**FR-032 — Postulación en actividad hija**  
La solicitud se presenta directamente en la actividad hija que acepta expositores. El formulario definitivo solicita únicamente tres campos: **tema propuesto**, **objetivo de la plática** y **experiencia relacionada con el tema** (sin campos adicionales en esta etapa; cualquier detalle logístico o material complementario se acuerda por correo electrónico).

**FR-033 — Revisión de postulación**  
Las solicitudes pueden ser aprobadas o rechazadas por un instructor autorizado o por Super Admin, según los permisos de la actividad.

**FR-034 — Notificación de resultado**  
El solicitante recibirá una notificación cuando su solicitud sea aprobada o rechazada.

**FR-035 — Acceso temporal**  
Una vez aprobado, el alumno o externo recibe privilegios de expositor únicamente para esa actividad.

**FR-036 — Búsqueda e invitación directa**   
Super Admin e instructores autorizados podrán buscar alumnos y externos registrados para invitarlos a una actividad en estado `Reclutando`. Si un `Instructor` desea impartir un tema puede añadirse como responsable; si participa como asistente sin ser responsable, puede decidir exponer sin requerir privilegios de expositor.

**FR-037 — Reglas durante publicación parcial (Evento Padre `Publicado` + actividad hija `Reclutando`):**  
Si el Evento Padre ya pasó a estado `Publicado` mientras un Taller o Foro hijo continúa en estado `Reclutando`:
  1. Los enlaces de invitación directa para externos quedan **caducados** y no permiten nuevas altas automáticas.
  2. La postulación abierta en esa actividad hija acepta **únicamente a `Alumnos`** que aún deseen participar como expositores.
  3. Si no existen alumnos postulados, la impartición queda respaldada por el **Instructor responsable** de la actividad.
  4. Para incorporaciones de último momento durante ese estado, tanto el **Instructor responsable** de la actividad como el **Super Admin** conservan permiso para **agregar manualmente** al miembro requerido (respetando el límite máximo de 10 expositores y el registro auditable).


**Distinción importante:** `Reclutando` en el evento padre abre la convocatoria general y permite descubrir oportunidades. `Reclutando` en una actividad hija indica que esa actividad específica acepta postulaciones. Los dos estados no deben confundirse.

## 6.5 Administración de actividades hijas

**FR-040 — Crear actividad**  
Super Admin podrá crear una actividad dentro de un evento padre o como actividad independiente, registrando tipo, título, descripción, portada opcional por URL (sin subida física de archivos), fechas, cupo, ubicación/geocerca (en presenciales), responsable(s) con respaldo, XP individual, dificultad, contenido y reglas de asistencia correspondientes.

**FR-041 — Responsable titular**  
Toda actividad deberá tener al menos una persona responsable registrada. La estructura definitiva permitirá representar uno o más responsables, conforme a la regla de producto.

**FR-042 — Alumno titular con respaldo**  
Un alumno podrá figurar como titular o impartir una actividad cuando exista respaldo de un instructor. Super Admin registra la responsabilidad y el respaldo correspondiente.

**FR-043 — Propuesta por correo**  
La acción de proponer un tema abrirá el cliente de correo del instructor mediante `mailto`. La revisión, aclaraciones y acuerdos de contenido se realizan fuera de la plataforma.

**FR-044 — Contenido final controlado**  
El instructor no tendrá un CMS para modificar directamente el contenido final. Super Admin será responsable de registrar y publicar la información aprobada.

**FR-045 — Cupo**  
La actividad podrá tener cupo máximo o capacidad ilimitada cuando así lo configure Super Admin. Si alcanza el cupo, se informará al usuario que ya no hay lugares disponibles.

**FR-046 — Liberación de cupo**  
Cuando un alumno cancele su reservación antes de que comience la actividad, el cupo se libera, incluso si faltan pocos minutos para el inicio. La reservación cancelada permanece en el historial correspondiente.

**FR-047 — XP y dificultad independientes por actividad**  
Toda actividad (sea hija de un evento padre o independiente) tendrá configurados su propio XP individual —propuesto por el instructor o acordado con Super Admin— y su nivel de dificultad (``Básico``, ``Intermedio`` o ``Avanzado``).

**FR-048 — Restricción de fechas de actividades hijas dentro del Evento Padre:**  
Al crear o editar una actividad hija perteneciente a un Evento Padre, su `fecha_inicio` no podrá ser anterior a la `fecha_inicio` del Evento Padre y su `fecha_fin` no podrá ser posterior a la `fecha_fin` del Evento Padre. En el caso de **Cursos hijos** (sin `fecha_fin` propia), su `fecha_inicio` deberá ubicarse dentro del rango del Evento Padre y concluirán con el cierre del Evento Padre. Si el Super Admin intenta reducir el rango de fechas de un Evento Padre que ya tiene hijas registradas fuera del nuevo intervalo, el sistema deberá advertirlo e impedir la inconsistencia.


## 6.6 Inscripción al evento padre

**FR-050 — Reservar el evento**  
El alumno podrá reservar su lugar en el evento padre. La plataforma generará un folio que acredite la inscripción al evento.

**FR-051 — Cambio de estado al iniciar**  
Cuando llegue la fecha y hora de inicio configuradas, el estado del alumno dentro del evento padre cambiará automáticamente a `Participando`.

**FR-052 — Alcance del estado Participando**  
`Participando` indica que la inscripción del miembro se encuentra dentro del periodo activo del evento padre. No acredita asistencia presencial en las actividades hijas.

**FR-053 — Conteo general sin listas de asistencia en el Evento Padre**  
El evento padre **no cuenta con listas de asistencia general ni validación por geolocalización**; únicamente mantiene el conteo de miembros inscritos/participando y emite el folio verificable de inscripción al evento padre para mostrarlo al instructor cuando se requiera comprobar participación.

**FR-054 — Inscripción automática al Evento Padre al reservar una actividad hija**  
Cuando un miembro reserve directamente una actividad hija cuyo Evento Padre se encuentre en estado `Publicado` y aún no esté inscrito al Evento Padre, el sistema lo inscribirá automáticamente al Evento Padre en la misma operación, generando tanto el folio del evento padre como el de la actividad hija. Si el alumno cancela posteriormente esa actividad hija antes de su inicio, su inscripción al Evento Padre permanecerá activa.

**FR-055 — No duplicar XP por el evento padre**  
La participación efectiva, asistencia y obtención de XP se gestionan en cada actividad hija en la que el alumno decida inscribirse.

> **Sin listas de asistencia ni geocerca en el Evento Padre:** El Evento Padre **no tiene listas de asistencia general** ni validación por geolocalización. Al inscribirse, el alumno recibe su **folio de inscripción/participación del Evento Padre**, el cual presenta directamente al instructor cuando éste necesite confirmar su inscripción o participación en el evento. **Participación efectiva en actividades hijas:** La asistencia presencial, el avance en cursos y la obtención de XP se gestionan individualmente en cada actividad hija en la que el alumno decida inscribirse.

## 6.7 Inscripción a actividades hijas

**FR-060 — Reservación**  
El alumno podrá reservar una actividad publicada si existe cupo.

**FR-061 — Activación por fecha/hora**  
Cuando llegue la fecha y hora programadas, la reservación pasará al estado activo que corresponda al tipo de actividad. La transición no significa automáticamente que exista asistencia confirmada.

**FR-062 — Cancelación por el alumno**  
El alumno puede cancelar su reservación hasta antes del inicio de la actividad. Al cancelar, libera el cupo y no recibe la penalización por inasistencia.

**FR-063 — Después del inicio**  
Una vez iniciada la actividad, el alumno no puede eliminar unilateralmente la asistencia o borrar la inscripción como si nunca hubiera existido. La resolución de una salida anticipada o incidencia corresponde al instructor autorizado.

**FR-064 — Historial**  
Las cancelaciones y cambios de estado conservarán el historial administrativo necesario para auditoría y verificación.

**FR-065 — Filtrado por turno en actividades presenciales**  
Para alumnos con turno ``AM`` (05:00–14:00) o ``PM`` (14:00–22:00), el catálogo mostrará las actividades presenciales correspondientes a su rango horario. Para alumnos con turno ``Mixto`` (05:00–22:00), se mostrarán todas las actividades. Si el alumno tiene ``turno = No definido``, verá todas las actividades acompañadas de un banner que lo invite a configurar su turno en ``Mi perfil`` y señale visualmente el turno de cada actividad (por ejemplo, actividad de la tarde).

**FR-066 — Bloqueo por nivel de dificultad (solo alumnos)**
Un alumno solo podrá inscribirse a actividades cuya dificultad sea menor o igual a su nivel actual (``Básico``, ``Intermedio`` o ``Avanzado``). Si su nivel es inferior al requerido por la actividad, la inscripción quedará bloqueada hasta que alcance dicho nivel en futuras actividades.

**FR-067 — Bypass total para `Instructor` y `Externo`:**  
Los usuarios con rol Instructor o Externo evaden los filtros de turno y el bloqueo por dificultad, pudiendo visualizar y participar en actividades de cualquier horario o nivel (sujeto al flujo de integración inicial del Externo en la Sección 6.15).

**FR-062.1 — Cambio directo de horario / lista antes del inicio (Talleres y Foros)**  
Si un alumno se equivocó al elegir la materia/horario (o «Participo por cuenta propia») al reservar un Taller o Foro, podrá usar la acción **«Cambiar horario / lista»** únicamente **antes de `fecha_inicio`** (hora servidor `America/Cancun`) para actualizar su selección directamente sobre su inscripción activa, **sin cancelar ni soltar su cupo**, conservando exactamente su mismo código de folio estable, sin generar duplicados y sin alterar su vínculo principal en «Mis clases». Una vez iniciada la actividad (`>= fecha_inicio`), el cambio unilateral de lista queda bloqueado; cualquier aclaración o comprobación posterior se atiende con los instructores responsables o Super Admin dentro de las +24 horas apoyándose en el folio verificable.

## 6.8 Vinculación histórica durante la inscripción

**FR-070 — Asignación a lista específica o general al reservar una actividad**  
Al reservar una actividad presencial, la asignación de lista sigue cuatro reglas exactas sin modificar el vínculo vigente en «Mis clases»:
1. **Vínculo coincidente:** Si el instructor vinculado del alumno en «Mis clases» (`Profesor A`) es responsable de la actividad, el alumno queda asignado **en automático** a la lista específica de `Profesor A` guardando la fotografía histórica de su materia y horario (sin mostrar modal).
2. **Vínculo no coincidente o alumno sin vínculo en «Mis clases»:** Si `Profesor A` no es responsable de la actividad (o el alumno no tiene vínculo en «Mis clases») y los instructores responsables tienen clases registradas, se mostrará un modal únicamente para el control de lista de esa actividad permitiendo elegir un bloque `[Materia - Horario - Profe Responsable]` o **«Participo por cuenta propia»** (lista general), sin crear ni alterar el vínculo en «Mis clases». El modal incluirá la indicación obligatoria: *"Selecciona un horario solo si llevas clase con este instructor; si no, elige «Participo por cuenta propia»."*
3. **Responsables sin clases registradas:** Si ninguno de los instructores responsables de la actividad tiene clases registradas en «Mis clases», se omitirá el modal y el alumno quedará asignado directamente a la **lista general** (`Participo por cuenta propia`).
4. **Fotografía histórica inmutable:** En todos los casos se guarda la fotografía histórica del horario/instructor asignado a la actividad (o la marca de participación por cuenta propia), de modo que cambios futuros de semestre no alteren listas ni folios históricos.

**FR-071 — Responsable e instructor académico separados**  
Cuando la actividad sea organizada por instructores distintos al vínculo principal de «Mis clases», el seguimiento del historial general del alumno se mantiene intacto en «Mis clases» para su `Profesor A`, mientras el control operativo de la lista de la actividad pertenece al instructor responsable seleccionado o a la lista general.

**FR-072 — Vistas filtradas**  
Las listas por instructor, clase y horario se construirán como vistas filtradas sobre las mismas inscripciones/asistencias. No se crearán registros duplicados para alimentar cada lista.

**FR-073 — Lista general**  
Los miembros que no tengan vínculo académico aplicable, no lo recuerden o participen por cuenta propia podrán aparecer en la lista general. Las reglas de clasificación deberán evitar que un alumno asignable a una lista específica también aparezca duplicado en la lista general.

## 6.9 Asistencia de talleres y foros

**FR-080 — Métodos de validación**  
Los talleres y foros presenciales usarán una combinación de:

1. PIN numérico temporal.
2. Geolocalización mediante la geocerca de la actividad.
3. Checklist de asistencia para resolver incidencias y permitir una corrección manual autorizada.

Los cursos no utilizan PIN ni geolocalización para acreditar su progreso. El evento padre tiene su propio registro general, descrito en 6.6.

**FR-081 — Preparación y formato del PIN**  
Super Admin configura el PIN al crear o editar el bloque de actividad. Para pasar un Taller o Foro presencial al estado `Publicado`, el PIN es obligatorio y debe constar exactamente de **6 dígitos numéricos**. El PIN es visible únicamente para Super Admin, instructores responsables y expositores aprobados (nunca para alumnos regulares) y su validación cuenta con protección de límite de peticiones (*rate-limit*) dedicada.

**FR-082 — Habilitación**  
La validación se habilita exactamente en la fecha y hora de inicio de la actividad.

**FR-083 — Ventana de validación automática**  
El alumno tendrá 15 minutos desde la hora programada de inicio para completar la validación automática. Después de ese plazo, la validación automática se cierra y los casos pendientes deberán resolverse con el instructor autorizado.

**FR-084 — Secuencia de validación automática (PIN → GPS) e intentos**  
Dentro de la ventana de 15 minutos calculada exclusivamente con la hora del servidor (`America/Cancun`), la validación automática sigue dos pasos con contadores independientes:
1. Primero el alumno ingresa y valida el **PIN** (máximo **3 intentos**).
2. Al aprobarse el PIN, la aplicación dispara automáticamente el **1.er intento de geolocalización** contra la geocerca propia de la actividad. Si falla por ubicación fuera de rango, el alumno dispone de hasta **2 reintentos manuales** (botón *«Volver a validar ubicación»*), sumando **3 intentos de geolocalización en total**.
3. Si el usuario aún no otorga permiso de ubicación o tiene el GPS desactivado en su dispositivo, la aplicación solicitará activarlo **sin descontar intentos en el servidor** hasta que se envíen coordenadas reales.
4. Si se agotan los intentos de PIN o GPS, o vence la ventana de 15 minutos, no se penaliza automáticamente por el fallo técnico y el registro pasa a revisión manual dentro de las +24 horas.

**FR-085 — Validación satisfactoria**  
Cuando el PIN y la geolocalización sean correctos, la asistencia queda confirmada automáticamente.

**FR-086 — Incidencias**  
Si una de las validaciones automáticas falla, la asistencia queda pendiente de revisión manual. El registro debe identificar cuál fue el método aplicado y el resultado de los intentos.

**FR-087 — Checklist manual**  
El instructor autorizado puede confirmar manualmente la asistencia de un alumno que se presentó, pero no logró completar correctamente la validación automática.

**FR-088 — Retirar una asistencia**  
El instructor también puede retirar una asistencia previamente confirmada, incluso si PIN y geolocalización funcionaron. Debe quedar registro de quién realizó el cambio, cuándo y por qué; se recomienda exigir una justificación obligatoria.

**FR-089 — Cierre de correcciones**  
Los instructores tendrán hasta 24 horas después de la hora programada de finalización de la actividad para resolver incidencias y correcciones. Al vencer el plazo, la lista se cierra y se determinan las inasistencias correspondientes.

**FR-090 — Permisos de corrección**  
Cada instructor responsable corrige las asistencias de los alumnos vinculados a sus propias clases/listas en esa actividad. No corrige la lista específica de alumnos de otro instructor.

**FR-091 — Lista general para incidencias**  
Los instructores responsables pueden resolver los casos que estén en la lista general según la autorización definida para la actividad.

**FR-092 — Permiso, datos mínimos y vigencia de acceso del expositor**  
El expositor aprobado puede consultar el PIN de la actividad y apoyar exclusivamente en la **lista general**, donde recibe únicamente los datos mínimos necesarios: **nombre completo, número de control y estado de asistencia**. No puede consultar ni corregir listas específicas de instructores. Al cerrarse la ventana de **+24 horas** posteriores a `fecha_fin`, el acceso del expositor al PIN y a la lista general (datos de terceros) **caduca automáticamente**; a partir de ese momento conserva de forma permanente y en solo lectura únicamente su propio historial personal de participación (título, evento padre si aplica, tipo, fechas, rol, estado final y acreditación para el logro de 5 exposiciones).

**FR-093 — Varias clases/horarios**  
Si un instructor tiene más de una clase u horario, cada lista específica se distingue por su clase y horario. Además, puede existir una lista general para los casos no asignados a una lista específica.

**FR-094 — Consulta no equivale a corrección**  
La posibilidad de visualizar una lista y la autorización para modificar una asistencia se controlan como permisos separados.

**FR-095 — Independencia del plazo de +24 horas frente al cierre del Evento Padre:**  
Aunque el Evento Padre y el Taller o Foro hijo hayan pasado a estado `Finalizado`, el instructor autorizado **conserva completas las 24 horas posteriores a la `fecha_fin` programada de esa actividad** para confirmar o retirar asistencias ante excepciones, quedando dicha corrección bajo su responsabilidad y con registro auditable (autor, fecha, método y motivo).

## 6.10 Cursos asíncronos

**FR-100 — Estructura del curso**  
Un curso se organiza en la jerarquía completa **módulos → temas → subtemas opcionales → bloques de contenido** (`Título`, `Párrafo`, `Lista`, `Imagen`, `Video`, `Documento` y `Enlace externo`). Cada nodo conserva un identificador estable para que reordenar el contenido no rompa el progreso registrado. Los bloques de texto (`Párrafo` y `Lista`) admiten únicamente **Markdown básico en línea** (`**negritas**`, `*cursivas*` y `` `código` ``), sin HTML ni enlaces o imágenes incrustados dentro del párrafo.

**FR-101 — Recursos de contenido por enlace**  
La plataforma referencia todos los recursos multimedia y documentales mediante enlaces embebibles (`YouTube` para videos y `Google Drive /preview` para documentos e imágenes) o enlaces externos, sin almacenar archivos pesados en el servidor (`FR-109.2`).

**FR-102 — Lectura de texto e imágenes**  
Para los contenidos de lectura, el sistema registrará que el alumno recorrió el contenido hasta el final. Este registro indica que llegó al final de la sección; no debe interpretarse como prueba de comprensión.

**FR-103 — Videos**  
Los videos de YouTube se considerarán completados cuando el reproductor registre al menos el **70 %** de reproducción. La plataforma debe apoyarse en los eventos de reproducción disponibles en el reproductor integrado.

**FR-104 — Enlaces de evaluación externa**  
Los enlaces a Moodle u otras evaluaciones externas se marcarán como visitados cuando el alumno abra el recurso. Comunidad UNIX no verificará la calificación ni el resultado obtenido en la plataforma externa.

**FR-105 — Finalización automática**  
El curso se marca automáticamente como completado (`Terminado`) cuando el alumno termina todos los elementos obligatorios configurados para el curso. Una vez alcanzado `Terminado` y acreditado su XP, las ediciones posteriores del curso realizadas por Super Admin **no revierten** el estado ni el XP de quienes ya lo concluyeron.

**FR-106 — Sin evaluación interna obligatoria**  
La evaluación académica podrá realizarse en Moodle u otra plataforma del instructor. La visita al enlace puede registrarse, pero el resultado permanece fuera de Comunidad UNIX mientras no exista integración o confirmación explícita.

**FR-107 — Cursos independientes**  
Los cursos independientes no generan penalización de -195 XP por el simple hecho de permanecer en estado `Cursando`. La penalización general por inasistencia no aplica a los cursos independientes.

**FR-108 — Curso dentro de evento padre**  
Si un curso perteneciente a un evento padre permanece sin concluir (`Por asistir` o `Cursando`) al finalizar el evento padre, el alumno no obtiene los XP individuales de ese curso y recibe la penalización de `-195 XP`, conservando su participación incompleta en el historial. Quienes ya habían alcanzado `Terminado` no se ven afectados. Los cursos asíncronos no se filtran por turno (`AM`/`PM`) y permanecen visibles para todos los alumnos (sujetos únicamente a la regla de dificultad), tanto si son hijos de un evento padre como independientes.

**FR-109 — No cancelar el avance del alumno**  
El alumno no tendrá una acción ordinaria para cancelar un curso como si fuera una actividad presencial. Si deja de avanzar, su registro permanece en el estado que corresponda, por ejemplo `Cursando`.

**FR-119.1 — Estructura modular y constructor por bloques (Super Admin):**   
Al editar una actividad de tipo `Curso`, el Super Admin accede a un constructor organizado en múltiples **módulos (secciones)** configurables con título y orden propio.
- Dentro de cada módulo puede agregar elementos de forma flexible mediante la acción **`+ Agregar elemento`**, sin obligación de utilizar todos los tipos (por ejemplo, un módulo puede contener únicamente título, párrafo e imagen). Los tipos de bloque soportados son:
    1. **Título / Subtítulo**. 
    2. **Párrafo**. 
    3. **Listas**
    4. **Imagen** *(por enlace público embebible o visor `/preview` de Google Drive)*
    5. **Video** *(únicamente enlace de YouTube)*
    6. **Documento** *(PDF, Word `.docx` o Google Docs vía visor `/preview` de Google Drive)*
    7. **Enlace externo** *(por ejemplo, evaluaciones en Moodle u otros sitios externos)*
  - Al ingresar un enlace, el sistema valida las reglas del tipo elegido, normaliza la URL (ID de YouTube o formato `/preview` de Google Drive) y despliega una **vista previa embebida en vivo** dentro del editor para comprobar antes de guardar que el recurso sea accesible.

**FR-109.2 — Política oficial de plataformas y gestión de enlaces (cero carga de archivos pesados):**   
La plataforma no almacena archivos binarios de video ni documentos pesados en el servidor; todo recurso multimedia o documental se referencia por enlace.
  - **Videos:** se acepta **únicamente YouTube** (en modalidad *Público* o *No listado*). No se admite Google Drive para video debido a limitaciones de cuota y de medición de reproducción.
  - **Documentos e imágenes embebidas:** se admite **Google Drive mediante el visor `/preview`** (PDF, Word `.docx`, Google Docs e imágenes), así como enlaces directos públicos para imágenes.
  - **Responsabilidad operativa:** en el acuerdo por correo electrónico con cada instructor, la administración deberá indicar explícitamente los requisitos de acceso público del enlace (YouTube público/no listado y Google Drive configurado como *«Cualquier persona con el enlace puede ver»*).

**FR-109.3 — Visualización integrada y barra de progreso por módulo (vista del miembro):**  
Cada módulo muestra su propia **barra de progreso individual** y renderiza los recursos dentro de la misma interfaz mediante contenedores embebidos equivalentes según plataforma (`iframe`/`HtmlElementView` en Web y `WebView` en móvil), acompañados de un botón discreto de respaldo *«Abrir en nueva pestaña»*.
  - El progreso del módulo se calcula sobre sus elementos obligatorios bajo las siguientes reglas:
    1. **Texto, listas, imágenes y documentos (/preview):** se marcan completados al llegar al final del **scroll** del módulo o al abrir el recurso. Si el contenido del módulo es breve y cabe completo en pantalla sin barra de desplazamiento, se marca completado automáticamente tras unos segundos de lectura (3 a 5 segundos) o al presionar *«Siguiente módulo»*.
    2. **Videos de YouTube:** llegar al final del scroll no basta si el módulo contiene un video obligatorio; el bloque requiere al menos **70 % de reproducción** para marcarse como completado.
    3. **Enlaces externos (ej. Moodle):** requieren que el usuario haga clic para abrir el enlace (registrando la apertura sin verificar calificaciones externas).
  - Cuando todos los módulos obligatorios alcanzan el **100 %**, el curso cambia automáticamente a estado **`terminado`** y acredita el XP individual correspondiente (para el rol `Alumno`).

**FR-109.4 — Cancelación administrativa excepcional de un curso**  
Aunque el alumno no dispone de cancelación ordinaria sobre un curso (`FR-109`), Super Admin **sí podrá cambiar un Curso a estado `Cancelado`** en circunstancias excepcionales, requiriendo **confirmación explícita y un motivo obligatorio** que brinde contexto a los usuarios afectados. Al cancelarse un curso:
1. Se conserva el historial administrativo sin borrado físico.
2. Se revocan los folios de quienes no lo concluyeron y **no se aplica la penalización de `-195 XP`** a los alumnos que permanecían en estado `Cursando` (incluso si el curso pertenecía a un Evento Padre).
3. Para alumnos que ya habían alcanzado el estado `Terminado` antes de la cancelación, aplica la regla de conservación y reversión excepcional descrita en `FR-114`.

> **Exención de filtro por turno:** Los cursos asíncronos son visibles para todos los turnos (`AM`, `PM`, `Mixto` y `No definido`), sujetos únicamente a la regla de dificultad para alumnos.

## 6.11 XP, niveles y penalizaciones

### 6.11.1 XP de actividad independiente

**FR-110 — Propuesta de XP**  
Cuando un instructor solicita crear una actividad, puede proponer cuántos XP considera adecuados, sin importar si se trata de una actividad independiente o hija de un evento padre.

**FR-111 — Acuerdo administrativo**  
Si el instructor no propone una cantidad, Super Admin acuerda el valor con él. La negociación y confirmación se realizan por correo electrónico. Super Admin registra el valor acordado en la plataforma.

**FR-112 — XP individual**  
Cada actividad, independientemente de si es independiente o hija de un evento padre, tiene una cantidad de XP propia configurada. El evento padre no distribuye XP global entre sus actividades hijas.

### 6.11.2 XP de evento padre

**FR-113 — Acreditación de XP**  
Los XP se otorgan cuando el alumno completa satisfactoriamente la actividad:
- Talleres y Foros: asistencia confirmada.
- Cursos: finalización automática conforme a sus condiciones de acreditación.

**FR-114 — Cancelación de actividades y regla posterior a la acreditación de XP**  
Si una actividad (hija o independiente) se cancela antes de acreditar XP, no otorga puntos, invalida sus folios asociados y no genera penalizaciones a sus inscritos. Cuando ya existan movimientos de XP acreditados, aplican las siguientes reglas de protección del historial inmutable:
1. **Talleres y Foros presenciales:** Una vez cerrada la ventana de **+24 horas** tras `fecha_fin` y acreditado el XP correspondiente, queda **bloqueada** la transición de la actividad a estado `Cancelado`. Ante un error administrativo excepcional posterior, nunca se borran ni alteran filas del historial de XP; se registra únicamente un **movimiento compensatorio de reversión** (cantidad negativa con motivo obligatorio y clave de idempotencia).
2. **Cursos asíncronos:** Si Super Admin cancela excepcionalmente un curso cuando ya existen alumnos en estado `Terminado`, dichos alumnos **conservan por defecto el XP legítimamente obtenido** (mientras los alumnos en `Cursando` quedan exentos de `-195 XP`). La reversión compensatoria en el historial de XP, junto con la revocación de folios y notificación a los afectados, procede únicamente si Super Admin confirma de forma explícita una **anulación por error administrativo** (por ejemplo, curso duplicado o inválido).

**FR-115 — Cursos incompletos**  
Un curso hijo que permanezca sin concluir (Por asistir o Cursando) al finalizar el evento padre no se considera completado y no acredita los XP individuales configurados para esa actividad. El alumno recibe la penalización de -195 XP, conforme a FR-108.

**FR-116 — Momento de acreditación y penalización**  
Los XP se acreditan individualmente por actividad sin depender del cierre del evento padre:
- **Talleres y Foros presenciales:** tanto la acreditación de `+puntos_xp` (asistencias confirmadas) como la penalización de `-195 XP` (inasistencias no canceladas de alumnos, con su notificación correspondiente) se ejecutan mediante un proceso idempotente al **cierre definitivo de las +24 horas** posteriores a la `fecha_fin` programada, una vez congelada la lista de correcciones.
- **Cursos asíncronos:** el XP individual se acredita al completarse automáticamente todos los elementos obligatorios; el cierre del evento padre evalúa únicamente los cursos hijos que permanezcan sin concluir (Por asistir o Cursando).

**FR-117 — Historial de movimientos**  
Cada otorgamiento, penalización, ajuste o reversión se registra como movimiento independiente. El saldo no debe ser la única fuente de verdad. El historial debe ser auditable e idempotente para evitar aplicar dos veces el mismo movimiento.

### 6.11.3 Penalización por inasistencia

**FR-119 — Cantidad**  
La penalización definida es de **195 XP exactos**.

**FR-120 — A quién aplica**  
La penalización se aplica a alumnos, no a instructores ni externos.

**FR-121 — Inasistencia a actividad presencial**  
Cuando el alumno reservó una actividad y no asistió, no canceló antes del inicio y su asistencia queda sin confirmar al cierre de la lista, se aplica la penalización de 195 XP.

**FR-122 — Cancelación previa**  
Si el alumno cancela la reservación antes del inicio de la actividad, no recibe penalización y el cupo se libera.

**FR-123 — Salida anticipada o emergencia**  
Si el alumno se retira antes de terminar por una emergencia u otra circunstancia, el instructor decide si conserva o retira la asistencia. La decisión debe quedar registrada y, cuando retire una asistencia previamente confirmada, debe incluir justificación.

**FR-124 — Una vez por actividad**  
La penalización se aplica como máximo una vez por alumno y por actividad. Los reintentos de GPS, las incidencias duplicadas o las correcciones no deben generar deducciones repetidas.

**FR-125 — Actividad cancelada**  
Una actividad cancelada no genera penalización por inasistencia a sus inscritos.

**FR-126 — Cursos independientes**  
Los cursos independientes no reciben la penalización por inasistencia general.

**FR-127 — Curso hijo incompleto**  
En el caso especial de un curso dentro de un evento padre que termina con el alumno sin concluir (Por asistir o Cursando), se aplica -195 XP además de no acreditar los XP individuales de la actividad. Esta doble consecuencia está confirmada por el responsable del producto.

**FR-128 — XP negativa**  
El historial debe soportar movimientos negativos y saldos por debajo de cero si las reglas de XP así lo producen.

## 6.12 Folios y verificador

**FR-130 — Folio de actividad**  
Al reservar una actividad hija, el sistema genera un folio único y estable. El formato confirmado es:

- **Folio de actividad (reservación / participación):** `UNIX-{NUM_CONTROL}-{ID_EVENTO}-{ID_ACTIVIDAD}-{AAA}` *(donde `{AAA}` son 3 letras aleatorias; se mantiene estable ante correcciones de asistencia).*

**FR-131 — Folio de evento padre**  
La inscripción al evento padre también genera un folio que acredita que el miembro está inscrito. El formato específico del folio padre deberá distinguirse del folio de actividad en el diseño técnico.

- **Regla técnica de segmentos de folio:**  
Para garantizar unicidad escalable a largo plazo sin borrado histórico, los segmentos `{ID_EVENTO}` y `{ID_ACTIVIDAD}` corresponden a los **primeros 8 caracteres hexadecimales en mayúsculas** del UUID respectivo (sin guiones). Cuando una actividad sea **independiente** (sin Evento Padre), el segmento `{ID_EVENTO}` toma el valor fijo **`IND`** (ejemplo: `UNIX-21530001-IND-9F8E7D6C-KQP`). La unicidad se refuerza con restricción `UNIQUE` en base de datos y reintento automático del sufijo aleatorio (`{AAA}` o `{5DIG}`) ante colisión extrema.


**FR-132 — Estabilidad**  
El folio no cambia cuando cambia el estado de asistencia. Se conserva el mismo código y se actualiza el estado asociado.

**FR-133 — Estados consultables**  
El verificador mostrará si el folio acredita una reservación, inscripción activa, asistencia confirmada, finalización, inasistencia, cancelación o revocación, según el tipo de registro.

**FR-134 — Cancelación**  
Cuando una actividad se cancela, sus folios se invalidan o revocan, pero los registros del folio se conservan para auditoría. El verificador indicará que la actividad fue cancelada y que el folio ya no acredita participación.

**FR-135 — Corrección de asistencia**  
Una corrección de asistencia actualiza el estado asociado al folio y deja auditoría. No genera un folio nuevo.

**FR-136 — Verificador**  
El instructor o personal autorizado podrá ingresar un folio para consultar, de acuerdo con su permiso, el nombre del miembro, número de control, evento, actividad y estado actualizado.

**FR-137 — Folio de cinco exposiciones**  
Cuando un alumno haya impartido cinco exposiciones válidas, el sistema genera un folio único de logro para que el alumno lo presente a su jefe departamental. El jefe revisa y sella el documento o evidencia física para continuar el trámite del crédito complementario.

Este logro y su folio aplican exclusivamente a alumnos. Las exposiciones impartidas por usuarios con rol `Instructor` o `Externo` no se contabilizan para alcanzar este logro ni generan este folio.

**FR-138 — Alcance administrativo**  
Comunidad UNIX llega hasta generar y verificar el folio. La revisión, el sello y el procedimiento para otorgar el crédito siguen siendo físicos y quedan fuera de la automatización de la plataforma.

- **Criterio de conteo y alcance del folio de 5 exposiciones (`FR-137`):**
  - Aplica **exclusivamente a alumnos**; los roles `Instructor` y `Externo` no acumulan exposiciones ni reciben este folio.
  - Cuentan únicamente **Foros** y **Talleres** en estado **Finalizado** (no cancelados) en los que el alumno haya sido expositor aprobado y haya impartido/participado efectivamente en la sesión. Los **Cursos** no cuentan.
  - Si participan varios alumnos expositores en la misma actividad (hasta el límite de 10), se acredita **+1 exposición válida a cada alumno expositor** que efectivamente la impartió.
  - Confirmación de impartición efectiva: Al cerrar la actividad, los alumnos expositores aprobados cuentan por defecto; si un expositor no se presentó, un instructor responsable o Super Admin puede desmarcar su impartición efectiva dentro de la ventana operativa de `+24 horas` para que no sume hacia el folio `UNIX-EXP5-...`.

**Formato del folio de logro por 5 exposiciones impartidas:** `UNIX-EXP5-{NUM_CONTROL}-{5DIG}` *(donde `{5DIG}` son 5 dígitos aleatorios; emisión única al cumplir el criterio).*

## 6.13 Notificaciones

**FR-140 — Notificaciones sin tiempo real**  
La plataforma no requiere entrega en tiempo real. Las notificaciones se consultan cuando el usuario inicia sesión, abre la campana o actualiza manualmente la página.

**FR-141 — Tipos de notificación**  
Como mínimo:

- Recordatorio de evento padre.
- Recordatorio de taller.
- Recordatorio de foro.
- Solicitud de expositor aprobada.
- Solicitud de expositor rechazada.
- Invitación relacionada con una actividad.
- Penalización aplicada.

**FR-142 — Datos de notificación**  
Cada notificación deberá incluir destinatario, tipo, título, mensaje, estado de lectura y fecha de creación. Cuando corresponda, se asociará con una actividad hija o con un evento padre.

**FR-143 — Recordatorios programados**  
Los recordatorios deben generarse antes del inicio correspondiente mediante un proceso programado. 
- **Anticipación y audiencia de recordatorios programados (`FR-143`):** El proceso programado generará recordatorios internos con **24 horas de anticipación** para **Eventos Padre** (dirigido a inscritos activos) y **1 hora de anticipación** para **Talleres y Foros** (dirigido tanto a **asistentes inscritos activos** como a **expositores aprobados**).
- **Control anti-duplicados:** La tabla `notificaciones` y el proceso programado implementarán una **clave única anti-duplicados** (por destinatario, tipo de recordatorio y evento/actividad) para evitar avisos repetidos ante reintentos o re-ejecuciones.

**FR-144 — Lectura**  
El usuario podrá identificar notificaciones leídas y no leídas. Abrir o marcar como leída una notificación debe actualizar el estado sin duplicar la notificación original.

**FR-145 — Integridad**  
Un proceso de recordatorios no debe generar duplicados para la misma persona, evento/actividad y tipo de recordatorio.

**Esquema observado:** el respaldo SQL incluye `id`, `usuario_id`, `tipo`, `titulo`, `mensaje`, `leida`, `fecha_creacion`, `actividad_id` y `macro_evento_id`. La presencia de `macro_evento_id` permite asociar una notificación directamente al evento padre.

## 6.14 Niveles y dificultad

La misma escala de clasificación (Básico, Intermedio y Avanzado) se utiliza tanto para determinar el nivel del alumno como para establecer la dificultad de las actividades.

Para determinar el nivel del alumno se considera su saldo de XP. Para establecer la dificultad de una actividad se considera la cantidad de XP individual configurada para ella.

| Nivel | XP |
|---|---:|
| Básico | 0–486 XP |
| Intermedio | 487–1200 XP |
| Avanzado | 1201 XP o más |

La clasificación se determina automáticamente, sin selección manual.

**Saldos negativos:** Cuando el saldo de XP de un alumno sea negativo (`< 0`), el valor numérico debe mostrarse visualmente en color rojo. Su nivel operativo permanece en Básico (estado de recuperación con los mismos permisos de nivel Básico).

## 6.15 Externos e integración a la comunidad

**Vigencia, bloqueo en `Borrador` y caducidad del enlace:** El mecanismo de invitación directa aplica únicamente a **Talleres y Foros** (nunca a Cursos).
    - **Activación y protección en `Borrador`:** El enlace solo es válido mientras la actividad esté en estado **`Reclutando`** (y, cuando pertenece a un Evento Padre, **únicamente mientras el Evento Padre también esté en `Reclutando`**). Si se intenta abrir mientras el evento o bloque sigue en `Borrador`, el sistema bloquea el acceso mostrando un aviso de que el enlace aún no está activo, **sin consumir el uso único ni registrar el primer acceso**. En la interfaz, la generación/envío de enlaces se deshabilita o advierte fuera de `Reclutando`.
    - **Caducidad automática:** Cuando el Evento Padre sale del estado `Reclutando` (por ejemplo, al pasar a `Publicado`), los enlaces de invitación asociados **caducan** automáticamente. En el caso de actividades **independientes** (sin Evento Padre), el enlace caduca en cuanto la propia actividad sale de `Reclutando`.

### 6.15.1 Estado inicial del externo

Cuando un usuario con rol `Externo` completa su perfil, queda en estado `En espera de asignación`.

Durante este estado, no tiene acceso al catálogo completo de actividades. En su lugar, visualiza la siguiente pantalla:

- **Mensaje:** "¡Bienvenido a Comunidad UNIX! Tu perfil está preparado. Estamos esperando que te asignen una actividad."
- **Badge:** `En espera de asignación`.

### 6.15.2 Incorporación mediante invitación a una actividad

Super Admin o un instructor autorizado puede invitar a un usuario `Externo` a participar en una actividad que se encuentre en estado `Reclutando`.

La invitación se realiza mediante una notificación con un enlace directo o mediante el intercambio del enlace de invitación.

El enlace debe estar respaldado por un registro/token de invitación asociado exclusivamente a la actividad correspondiente.

El comportamiento depende de si el externo ya tiene una cuenta:

- **Externo con cuenta:** Al abrir el enlace, el sistema lo dirige únicamente a la actividad invitada para completar el formulario de postulación/participación.
- **Externo sin cuenta:** El enlace lo dirige al proceso de registro/login. Después de completar su perfil, la aplicación conserva el enlace pendiente y lo redirige automáticamente al formulario de postulación/participación de la actividad invitada, siempre que esta continúe en estado `Reclutando`.
- **Invitación directa a actividad en `Reclutando` (un solo uso + auto-aprobación):** Super Admin o un instructor autorizado puede invitar a un externo enviándole una **notificación interna dentro de la plataforma** con enlace directo (o compartiéndole el enlace), respaldado por un **registro/token de invitación de un solo uso** hacia esa única actividad en estado `Reclutando`.
  - **Control de un solo uso y recarga de página:** El enlace queda asociado al **primer externo** que accede. Si ese **mismo externo recarga la página**, el sistema lo detecta y le permite continuar normalmente sin bloquearlo (además conserva acceso desde su **notificación interna**). Si **cualquier otro usuario** intenta abrir ese enlace, el sistema lo bloquea indicando que el enlace es de un solo uso.
  - **Aprobación automática:** Una vez que el externo invitado termina de enviar el formulario, su participación como expositor se **aprueba automáticamente** (sujeto a que exista cupo dentro del tope de 10 y la actividad siga en `Reclutando`).
  - **Requisito de seguridad obligatorio:** Antes de implementar el mecanismo de enlace/token de invitación en Backend y Frontend, se deberá consultar el **archivo de auditoría de seguridad**.

**Nota de seguridad:** El diseño técnico del enlace y del token de invitación deberá alinearse obligatoriamente con el archivo de auditoría debe incluir la seguridad correspondiente de dicho archivo.

### 6.15.3 Estado posterior a la actividad asignada

Al finalizar su actividad asignada, el externo recibe el estado `Invitación a integrarse`.

Durante este estado, visualiza la siguiente pantalla:

- **Mensaje:** "¡Terminaste tu actividad! Ahora puedes incorporarte a la comunidad y explorar todo el catálogo de actividades."
- **Badge:** `Invitación a integrarse`.

Este estado habilita el acceso del externo al catálogo completo de actividades de Comunidad UNIX.

### 6.15.4 Reglas de acceso y XP

- **Acceso al catálogo:** Una vez habilitada su integración, el externo puede explorar el catálogo completo de actividades.
- **Acceso por dificultad:** Puede incorporarse directamente a actividades de cualquier nivel de dificultad (`Básico`, `Intermedio` y `Avanzado`), sin necesidad de recorrer niveles previos.
- **Acceso por turno:** Puede incorporarse a actividades de cualquier turno disponible.
- **Sistema de XP:** El usuario con rol `Externo` no acumula XP positivos ni recibe penalizaciones de XP.

---

# 7. Estados y transiciones

Es importante no confundir el estado del evento/actividad con el estado de la inscripción del miembro ni con el estado de asistencia.

## 7.1 Estados del evento padre

| Estado | Significado | Visibilidad / comportamiento |
|---|---|---|
| `Borrador` | Evento en preparación interna. | Los instructores autorizados pueden consultar el contenedor y las actividades visibles como bloques; el público no accede a los borradores hijos. |
| `Reclutando` | Convocatoria general para explorar oportunidades de participación como expositor en actividades hijas. | Los miembros pueden consultar el evento y las actividades que aceptan postulaciones; no se requiere postulación al evento padre. |
| `Publicado` | Evento disponible para la comunidad. | Permite inscripción general y consulta de actividades hijas que estén publicadas. |
| `Finalizado` | Evento realizado y concluido. | Conserva historial y permite consultas según rol. |
| `Cancelado` | Evento que no se llevará a cabo como estaba previsto. | Conserva historial, invalida folios pertinentes y no penaliza a inscritos. |

`Finalizado` y `Cancelado` son estados distintos. Un evento que ya tuvo inscripciones no debe borrarse físicamente.

## 7.2 Estados de actividades hijas

| Estado | Significado | Comportamiento |
|---|---|---|
| `Borrador` | Actividad en preparación. | Visible solo para usuarios autorizados. |
| `Reclutando` | Actividad que acepta postulaciones de expositores. | Publica la convocatoria y los requisitos necesarios; no expone todo el contenido privado del borrador. |
| `Publicado` | Actividad lista para consulta e inscripción. | Se muestra a los miembros que pueden inscribirse. |
| `Finalizado` | Actividad realizada y terminada. | Se cierra la asistencia, se determina el resultado y se conserva el historial. |
| `Cancelado` | Actividad que no se llevará a cabo. | No otorga XP ni genera penalizaciones por esa actividad; sus folios se invalidan y se conserva el historial para auditoría. |


### Transiciones desde `Reclutando`

- **Aprobación de expositores:** La aprobación de expositores, incluyendo la aprobación del expositor que ocupa el cupo #10, **no** cambia automáticamente el estado de la actividad a `Borrador`.
- **Transición a `Publicado`:** Cuando una actividad transiciona de `Reclutando` a `Publicado`, todas las solicitudes de expositores que permanezcan pendientes se rechazan automáticamente y sus solicitantes reciben una notificación.

Una actividad hija mantiene su propio estado aunque el evento padre cambie de estado. Publicar el contenedor no obliga a publicar todas las actividades. Finalizar el evento padre no convierte retroactivamente una actividad hija ya finalizada en otra cosa.

## 7.3 Estados del miembro por tipo de registro

Los nombres exactos deben normalizarse con el Backend, pero el comportamiento funcional esperado es:

| Contexto | Estado | Significado |
|---|---|---|
| Evento padre | `Reservado` | El miembro apartó su lugar. |
| Evento padre | `Participando` | Llegó la fecha/hora del evento y la inscripción está activa. No demuestra por sí solo asistencia física. |
| Curso | `Reservado` | El alumno apartó su lugar o acceso. |
| Curso | `Inscrito` | El acceso está activo. |
| Curso | `Cursando` | El alumno inició el contenido y todavía no termina todos los elementos obligatorios. |
| Curso | `Finalizado` / `Terminado` | Cumplió todos los elementos obligatorios. |
| Curso | `Cancelado` | No es una acción ordinaria del alumno; el alcance administrativo de cancelación de una actividad completa debe tratarse como excepción. |
| Taller / Foro | `Reservado` | El alumno apartó su lugar. |
| Taller / Foro | `Esperando asistencia` | La actividad inició y falta validar o resolver su asistencia. |
| Taller / Foro | Asistencia confirmada | PIN + geolocalización correctos o checklist manual autorizado. |
| Taller / Foro | `Finalizado` | La actividad concluyó y la asistencia quedó resuelta. |
| Cualquier actividad | `Cancelado` | La actividad fue cancelada y no debe penalizar a sus inscritos. |

## 7.4 Transiciones confirmadas

- La reservación del evento padre cambia a `Participando` cuando llega la fecha y hora de inicio.
- La validación automática de talleres y foros se habilita al inicio y cierra a los 15 minutos.
- El checklist manual permanece disponible para los instructores hasta 24 horas después de la finalización programada.
- La asistencia confirmada puede ser corregida por el instructor autorizado, dejando auditoría.
- Una actividad cancelada no otorga XP, invalida sus folios asociados y no genera penalización
- Si el evento padre finaliza y un alumno continúa sin concluir (Por asistir o Cursando) en un curso hijo, esa actividad no cuenta como completada para su XP y se aplica la penalización confirmada.

## 7.5 Propagación de estados

La regla de publicación parcial está confirmada: el evento padre puede publicarse con hijas todavía en borrador y cada hija conserva su estado.

Al finalizar un Evento Padre se aplica cierre selectivo previa confirmación explícita del Super Admin cuando existan actividades vigentes (``FR-029.1``), respetando el historial de actividades ya finalizadas, canceladas o en borrador y preservando la ventana de +24 horas en Talleres y Foros (``FR-095``).

---

# 8. Reglas de negocio

| ID | Regla |
|---|---|
| RN-001 | Un alumno solo tiene una vinculación académica vigente a la vez. |
| RN-002 | La inscripción conserva una fotografía histórica de la vinculación vigente al momento de reservar. |
| RN-003 | El instructor académico y el responsable/invitador de una actividad son conceptos separados. |
| RN-004 | Cada actividad debe tener al menos un responsable registrado. |
| RN-005 | Un expositor es un privilegio temporal por actividad, no un rol permanente. |
| RN-006 | Puede haber más de un expositor en una actividad o tambien puede tener ningun expositor. |
| RN-007 | El expositor solo ayuda en la lista general; no accede a listas específicas de instructores. |
| RN-008 | Cada actividad hija tiene ubicación y geocerca propias cuando corresponda. |
| RN-009 | Evento Padre tiene ubicación meramente informativa sin geocerca, mientras que las geocercas y validaciones GPS aplican únicamente a Talleres y Foros presenciales (los Cursos siguen siendo en línea sin geocerca). |
| RN-010 | El alumno puede cancelar su reservación hasta antes del inicio; el cupo se libera. |
| RN-011 | Una reservación no acredita asistencia. |
| RN-012 | El PIN de taller/foro no es visible para el alumno dentro de su aplicación. |
| RN-013 | La validación automática de taller/foro se habilita a la hora de inicio y dura 15 minutos. |
| RN-014 | El alumno dispone de 3 intentos de PIN y, tras aprobarlo, 3 intentos totales de geolocalización (1 automático + 2 manuales), sin descontar intento si el dispositivo no tiene permiso/GPS activo. |
| RN-015 | El instructor puede resolver y corregir incidencias hasta 24 horas después del fin programado. |
| RN-016 | La corrección manual debe conservar autor, fecha, método y motivo cuando aplique. |
| RN-017 | Los instructores corrigen únicamente las listas específicas de alumnos bajo su responsabilidad. |
| RN-018 | Las listas son vistas sobre los mismos registros; no deben duplicar inscripciones. |
| RN-019 | Los cursos no usan PIN ni geolocalización para completar contenido. |
| RN-020 | Un video de YouTube requiere al menos 70 % de reproducción para contar como completado. |
| RN-021 | Los enlaces externos se marcan como visitados; no se verifica su resultado académico. |
| RN-022 | Las actividades hijas de un evento padre tienen XP propia. |
| RN-023 | Una actividad cancelada no otorga XP, invalida sus folios y no genera penalización a sus inscritos. |
| RN-024 | El evento padre no tiene XP global; las actividades hijas otorgan una recompensa de XP ya establecidos. |
| RN-025 | La penalización por inasistencia del alumno es de 195 XP, una vez por alumno y actividad cuando corresponda. |
| RN-026 | Los cursos independientes no reciben penalización de inasistencia. |
| RN-027 | Un curso hijo sin concluir (Por asistir o Cursando) al terminar el evento padre no acredita sus XP individuales y sí genera -195 XP para el alumno. |
| RN-028 | Cancelar un evento o actividad no penaliza al alumno por no asistir a algo que fue cancelado. |
| RN-029 | Los folios son estables: sus códigos no cambian al actualizar el estado de asistencia. |
| RN-030 | La corrección de asistencia modifica el estado del mismo folio y conserva auditoría. |
| RN-031 | El historial de XP debe soportar movimientos positivos, negativos y reversiones auditables. |
| RN-032 | Las notificaciones no requieren tiempo real. |
| RN-033 | El folio por cinco exposiciones se genera para alumnos; el trámite restante es físico. |
| RN-034 | Los instructores no tienen CMS para editar el contenido final de las actividades. |
| RN-035 | **Cupo máximo y cierre automático de solicitudes**: Cada **Foro** o **Taller** admite un máximo de **10 expositores aprobados** (los **Cursos** no tienen expositores). Al aprobarse el expositor número 10, todas las solicitudes pendientes restantes (#11 en adelante) se **rechazan automáticamente** y se notifica a los postulantes. De igual forma, al cambiar la actividad al estado ``Publicado``, cualquier solicitud pendiente se **rechaza automáticamente** con notificación. |
| RN-036 | **Permanencia en ``Reclutando``**: Aprobar expositores (incluso al alcanzar el máximo de 10) **no devuelve automáticamente** la actividad al estado ``Borrador``. El estado ``Reclutando`` funciona visualmente como un borrador privado visible para los expositores aceptados mientras se prepara la actividad. |
| RN-037| **No re-postulación y corrección de error humano:** Un alumno cuya solicitud de expositor haya sido rechazada **no podrá volver a postularse** a la misma actividad. Si el rechazo ocurrió por error humano del revisor, un instructor autorizado o Super Admin podrá **agregarlo/asignarlo manualmente** con sus permisos de gestión (respetando el tope de 10 y dejando registro auditable). |
| RN-038 | **Búsqueda e invitación directa de expositores**: Super Admin e instructores autorizados podrán buscar alumnos y externos registrados para invitarlos a una actividad en estado ``Reclutando``. Si un ``Instructor`` desea impartir un tema puede agregarse como responsable adicional; si participa como asistente sin ser responsable, puede decidir exponer sin requerir privilegios de expositor. |
| RN-039 | **Contingencia ante recursos rotos o inaccesibles:**.  Ningún alumno debe quedar bloqueado ni recibir penalizaciones (especialmente los `-195 XP` en cursos hijos al cierre del Evento Padre) por un enlace externo eliminado, privado o roto. **Videos de YouTube:** si el reproductor oficial reporta un error real del video (códigos `100` eliminado/privado, `101`/`150` inserción bloqueada por el propietario o `2` enlace inválido) o no logra cargar tras un tiempo límite razonable, el sistema **omite automáticamente la regla del 70 %** para ese bloque, permite completar el módulo y guarda una **marca silenciosa de recurso roto** para alertar al Super Admin. **Documentos e imágenes (`/preview`):** al completarse por scroll o apertura del enlace, un fallo de carga o permisos de Google Drive no impide avanzar; adicionalmente se ofrecerá al usuario una opción discreta de *«Reportar enlace roto»* para aviso administrativo. |
| RN-040 | **Estabilidad del progreso ante ediciones posteriores:**. Cada módulo y cada bloque dentro del temario del curso debe conservar un **identificador único e inmutable** para que correcciones de texto o reordenamientos no invaliden el avance registrado por los alumnos.. Si un curso ya publicado recibe modificaciones o nuevos bloques, los alumnos que ya se encontraban en estado **`terminado`** conservan su estado y su XP acreditado sin regresión; los cambios aplican únicamente a nuevos inscritos o alumnos aún en estado **`cursando`**. |
| RN-041 | **Auto-inscripción al Evento Padre:** Reservar una actividad hija cuyo Evento Padre está en `Publicado` inscribe automáticamente al miembro en el Evento Padre si aún no estaba inscrito; cancelar después la actividad hija mantiene activa la inscripción al padre. |
| RN-042 | **Control de listas sin alterar «Mis clases»:** Si el instructor vinculado en «Mis clases» no es responsable de la actividad, el alumno elige en un modal el horario de un responsable con quien lleve clase o «Participo por cuenta propia» (lista general), sin modificar su vínculo principal en «Mis clases». |
| RN-043 | **Disparador único al cierre de +24 h:** En Talleres y Foros, la acreditación de `+puntos_xp` y la penalización `-195 XP` (con notificación) se ejecutan de forma idempotente al congelarse la lista tras vencer las +24 h posteriores a `fecha_fin`. |
| RN-044 | **Portadas opcionales solo por URL:** Eventos Padre y Actividades admiten una portada opcional únicamente por enlace URL; no existe subida física ni almacenamiento de archivos de imagen en el servidor. |
| RN-045 | **Cambio de horario / lista antes del inicio:** En Talleres y Foros, antes de `fecha_inicio`, el alumno puede actualizar directamente su selección de lista («Cambiar horario / lista») sin cancelar ni liberar su cupo, manteniendo su mismo folio estable y sin modificar «Mis clases»; tras iniciar la actividad, el cambio unilateral queda bloqueado. |
| RN-046 | **Corte de acceso del expositor tras +24 h:** Al cerrarse la ventana de `+24 h` posterior a `fecha_fin`, el expositor pierde automáticamente el acceso al PIN y a la lista general (datos personales de terceros), conservando indefinidamente en solo lectura únicamente su propio historial personal de participación. |
| RN-047 | **Cancelación administrativa excepcional de cursos:** Super Admin puede cancelar un Curso en casos excepcionales con confirmación explícita y motivo obligatorio visible para contexto de los usuarios, conservando historial y sin aplicar `-195 XP` a quienes seguían en `Cursando`. |
| RN-048 | **Protección de XP acreditado y reversiones auditables:** Talleres y Foros cerrados tras `+24 h` no pueden transicionar a `Cancelado`; cualquier corrección posterior (o anulación explícita de un curso por error administrativo) se realiza exclusivamente mediante movimiento compensatorio de reversión auditable e idempotente en el historial de XP, sin borrar ni modificar filas previas. |
| RN-049 | **Horarios en «Mis clases»:** Solo se bloquean duplicados exactos `(instructor, materia, horario)`; se permiten franjas horarias cruzadas o solapadas entre distintas materias o grupos. |

---

# 9. Ubicaciones y geocercas

## 9.1 Reglas generales

- El evento padre tiene ubicación únicamente informativa (sin geocerca ni validación GPS).
- Cada actividad hija puede tener ubicación y geocerca distintas.
- Una actividad no hereda la geocerca del evento padre.
- Las geocercas específicas pueden partir del catálogo de sedes oficiales ITC y ajustarse por actividad.
- Una falla de GPS no debe interpretarse automáticamente como inasistencia si el alumno todavía puede ser validado por el instructor mediante el procedimiento manual.

## 9.2 Catálogo inicial de sedes reportado

Los siguientes valores corresponden al catálogo de ubicaciones que se informó que existe en `catalogos.py`. Deben contrastarse con el código actual antes de usarlos como fuente definitiva:

| Sede | Latitud | Longitud | Radio inicial |
|---|---:|---:|---:|
| Laboratorio de Sistemas | 21.1393802 | -86.8354692 | 19 m |
| Biblioteca | 21.139388 | -86.834533 | 12 m |
| Auditorio Cecilio Chi | 21.139108 | -86.834547 | 15 m |
| Cancha de Básquet | 21.139366 | -86.834027 | 20 m |
| Aula Magna | 21.138440 | -86.835021 | 17 m |
| ITC General | 21.138330 | -86.835490 | 150 m |
| Edificio S | 21.139166 | -86.835451 | 12 m |
| Edificio R | 21.13875 | -86.836089 | 12 m |
| Vinculación / Benito Juárez | 21.138737 | -86.834780 | 10 m |

**Importante:** estos radios iniciales corresponden a sedes para actividades presenciales (Talleres y Foros) y podrán ajustarse por actividad tras pruebas reales.

---

# 10. Requisitos no funcionales y de calidad

Los siguientes puntos expresan necesidades de calidad para la implementación. Los umbrales técnicos concretos deberán definirse con el equipo cuando se evalúe la arquitectura y la carga real.
- **Convención de prefijo API:** Todos los endpoints expuestos por el Backend Django (`accounts` y `events`) utilizarán el prefijo unificado `/api/`. El cliente Flutter no deberá duplicar dicho prefijo al consumir los endpoints.
- **Control de versiones de base de datos:** Los cambios de esquema aplicados en PostgreSQL/Supabase deberán versionarse mediante scripts incrementales idempotentes para evitar pérdida de datos al sincronizar con el servidor de producción.

## 10.1 Seguridad y autorización

- Aplicar permisos en Backend; no depender únicamente de ocultar botones en Flutter.
- Validar que cada instructor solo consulte o modifique los registros autorizados.
- Separar permisos de lectura y corrección.
- Restringir los datos personales a lo estrictamente necesario para cada función.
- Proteger PIN, folios y operaciones de asistencia contra modificaciones no autorizadas.

## 10.2 Integridad y trazabilidad

- No borrar físicamente actividades con historial de inscripciones, folios, asistencia o XP.
- Registrar quién realiza una corrección, cuándo la realiza y el motivo.
- Evitar movimientos duplicados de XP y notificaciones duplicadas.
- Mantener consistencia entre folios, inscripción, asistencia, cancelación y movimientos de XP.
- Conservar la referencia histórica de la vinculación académica de cada inscripción.

## 10.3 Disponibilidad y experiencia

- La interfaz debe informar claramente si una reservación está confirmada, si el cupo está lleno o si una validación de asistencia requiere ayuda.
- Los fallos de geolocalización deben ofrecer un camino de resolución manual.
- La navegación y los listados deben evitar cargar innecesariamente historiales completos; las consultas largas pueden usar paginación o carga progresiva.
- Las notificaciones pueden consultarse bajo demanda; no es requisito mantener una conexión en tiempo real.

## 10.4 Tiempo y consistencia

- Las fechas de eventos y actividades deben almacenarse y procesarse con zona horaria definida.
- Las ventanas de 15 minutos y 24 horas deben calcularse con base en la fecha/hora configurada de la actividad y no en la hora local del dispositivo del alumno.
- Los cierres y procesos automáticos deben ser idempotentes: ejecutarlos más de una vez no debe duplicar penalizaciones, XP o notificaciones.

---

# 11. Modelo conceptual de datos

Este apartado describe conceptos que el producto necesita representar. No es un diseño físico definitivo ni sustituye la revisión de Fiscal y Backend.

## 11.1 Entidades principales

| Entidad conceptual | Responsabilidad |
|---|---|
| Usuario / Perfil | Identidad, datos básicos, estado y rol. |
| Alumno | Datos académicos y número de control. |
| Instructor | Datos profesionales y relación con sus clases. |
| Externo | Identidad de miembro externo y organización/procedencia. |
| Clase / Horario | Materia, horario e instructor. |
| Vínculo académico | Relación vigente entre alumno y clase/horario. |
| Historial de vínculo | Fotografía de la relación académica usada en una inscripción. |
| Evento padre | Contenedor, fechas reales de ejecución, ubicación informativa, dificultad informativa, portada opcional por URL y estado. |
| Actividad hija | Curso, taller o foro; responsable(s), fechas, ubicación/geocerca, portada opcional por URL, XP individual, dificultad propia y contenido. |
| Inscripción al evento | Reserva general del miembro en un evento padre. |
| Inscripción a actividad | Reserva del miembro en una actividad hija. |
| Asistencia / participación | Evidencia de validación automática (contadores independientes de PIN/GPS), fotografía histórica del horario/lista asignada o marca de cuenta propia, corrección manual auditada y cierre idempotente tras +24 h. |
| Solicitud de expositor | Postulación a una actividad y su resolución. |
| Asignación de expositor | Privilegio temporal para una o más personas en una actividad. |
| Folio | Código estable que identifica una inscripción o logro verificable. |
| Historial de XP | Libro de movimientos de puntos, penalizaciones y reversiones. |
| Notificación | Mensaje dirigido a un usuario y asociado opcionalmente a evento o actividad. |
| Auditoría | Registro de acciones administrativas y correcciones sensibles. |

> **Contenido y progreso de Cursos (`JSONB` + tabla de avance):**.  La estructura editable del curso (lista ordenada de módulos y bloques con `id` fijo, tipo, contenido/URL normalizada y bandera de obligatoriedad) se almacena en la columna `actividades.contenido_bloques` (`jsonb`).   El avance individual de cada alumno **no** se escribe dentro del `jsonb` de la actividad; se registra en una tabla relacional dedicada de progreso por bloque (`usuario_id`, `actividad_id`, `modulo_id`, `bloque_id`, estado de completado, motivo de exención por recurso roto y fecha de actualización) para calcular las barras de progreso por módulo sin contención de escritura.


## 11.2 Relaciones funcionales esperadas

- Un evento padre puede contener muchas actividades hijas.
- Una actividad debe tener al menos un responsable; el producto debe permitir más de uno cuando corresponda.
- Una actividad puede tener varios expositores aprobados.
- Un usuario puede inscribirse a un evento padre y a varias actividades hijas de ese evento.
- Una inscripción a actividad puede tener una fotografía histórica del vínculo académico y una referencia independiente al responsable/invitador.
- Cada inscripción produce un folio estable.
- La asistencia se relaciona con una inscripción, no debe generar una inscripción duplicada.
- Cada movimiento de XP se relaciona con un evento, actividad o ajuste identificable.
- Las notificaciones pueden relacionarse con una actividad hija o con un evento padre.

---

# 12. Criterios generales de aceptación

Los siguientes escenarios sirven como referencia funcional para QA y desarrollo. Los tickets deberán convertirlos en casos de prueba específicos.

## 12.1 Inscripción y cupo

- Dado que una actividad tiene cupo disponible, cuando un alumno reserva, entonces el sistema registra una única inscripción y genera un folio estable.
- Dado que una actividad está llena, cuando otro alumno intenta reservar, entonces recibe un aviso de cupo completo y no se crea una inscripción adicional.
- Dado que un alumno cancela antes del inicio, cuando confirma la cancelación, entonces el cupo queda disponible y no se genera penalización.
- Dado que la actividad ya inició, el alumno no puede borrar unilateralmente una asistencia confirmada.

## 12.2 Asistencia de taller/foro

- Dado que la actividad llegó a su hora de inicio, el alumno puede iniciar la validación automática.
- Dado que el PIN y la geolocalización son correctos, la asistencia se confirma.
- Dado que falla la geolocalización, el alumno dispone de hasta tres intentos.
- Dado que no logra validar, el caso queda disponible para resolución manual por un instructor autorizado.
- Dado que un instructor corrige la asistencia, el sistema conserva quién hizo el cambio, cuándo y el motivo cuando aplique.
- Dado que vence el plazo de 24 horas posterior al fin de la actividad, la lista se cierra y las inasistencias pendientes se procesan una sola vez.

## 12.3 Cursos

- Dado que un subtema contiene texto e imágenes, cuando el alumno llega al final del contenido, se registra como visitado.
- Dado que un subtema contiene un video, no se marca como completado hasta registrar al menos el 70 % de reproducción.
- Dado que el alumno abre un enlace de evaluación externa, se registra la visita, pero no una calificación.
- Dado que todos los elementos obligatorios están completos, el curso se marca automáticamente como finalizado.
- Dado que un curso hijo permanece sin concluir (Por asistir o Cursando) cuando finaliza el evento padre, no acredita sus XP individuales individual de ese curso y se registra la penalización confirmada.

## 12.4 XP y cancelación

- Dado que el evento padre ya no maneja XP global ni reparto proporcional, cada actividad hija elegible (Taller, Foro o Curso) acredita de forma independiente los `puntos_xp` que tenga configurados al cumplirse sus criterios de asistencia o finalización.
- Dado que una actividad se cancela, su historial y registros se conservan, sus folios quedan invalidados y no se aplica penalización a sus inscritos.
- Dado que un alumno acumula una inasistencia penalizable en una actividad presencial (reservó, no canceló antes del inicio y queda sin asistencia confirmada al cierre) o deja un curso hijo sin concluir (Por asistir o Cursando) al finalizar el evento padre, el sistema genera un único movimiento de `-195 XP` por esa actividad, permitiendo saldo negativo.
- Dado que un miembro participa con rol `Instructor` o `Externo`, el sistema no le acredita XP positivo ni le aplica penalizaciones de `-195 XP`.

## 12.5 Expositores

- Dado que una actividad está en `Reclutando`, los miembros pueden consultar la convocatoria.
- Dado que un alumno o externo se postula a una actividad, la solicitud queda asociada a esa actividad específica.
- Dado que un autorizado aprueba o rechaza la solicitud, el estado se actualiza y el solicitante recibe una notificación.
- Dado que el expositor ya fue aprobado, puede consultar el PIN y apoyar en la lista general, pero no puede entrar a listas específicas de instructores.

## 12.6 Folios

- Dado que el alumno reserva una actividad, se genera un folio único.
- Dado que la asistencia cambia, el código del folio permanece igual y solo cambia el estado asociado.
- Dado que la actividad se cancela, el folio queda invalidado pero sigue consultable como historial.
- Dado que un alumno completa cinco exposiciones válidas, se genera un folio único de logro para iniciar el trámite físico de crédito complementario.

## 12.7 Notificaciones

- Dado que se acerca la fecha de un evento o actividad, el proceso programado genera el recordatorio sin duplicarlo.
- Dado que se aprueba o rechaza una solicitud de expositor, el solicitante recibe la notificación correspondiente.
- Dado que se aplica una penalización, el alumno recibe una notificación con el motivo y la cantidad de XP afectada.
- Dado que el usuario inicia sesión, abre la campana o actualiza la página, puede consultar las notificaciones disponibles sin requerir tiempo real.

---

# 13. Funcionalidad existente reportada y separación frente a lo pendiente

Esta sección evita mezclar la visión del producto con el estado real de implementación.

## 13.1 Existente en producción según el responsable

- Apartado «Mis clases» para que el instructor registre materias y horarios.
- Vinculación alumno–instructor–clase/horario.
- Un alumno mantiene una vinculación actual única.
- Los horarios distinguen grupos aunque tengan la misma materia, por ejemplo, Redes de 9:00–10:00 y Redes de 15:00–16:00.
- La funcionalidad se desplegó en el servidor.

La existencia reportada debe confirmarse con evidencia durante la auditoría del equipo: flujo en entorno, endpoints, modelos, migraciones, pruebas y comportamiento real.

## 13.2 No asumir como implementado

- Perfil detallado del alumno dentro del panel del instructor.
- Toda la lógica de listas por instructor, clase/horario y lista general.
- El nuevo flujo de convocatoria de expositor del evento padre.
- La distribución definitiva de XP y la penalización de 195 XP.
- La nueva semántica de los folios y el folio de cinco exposiciones.
- Las notificaciones descritas en este documento.
- Los cambios de estados y cierres de 15 minutos / 24 horas.

## 13.3 Forma de contrastar la implementación

En la siguiente fase de trabajo, cada integrante deberá reportar por módulo:

1. Implementado y desplegado.
2. Implementado pero no probado completamente.
3. Implementado solo parcialmente.
4. Diseñado, pero no implementado.
5. No implementado.
6. Contradicción con este PRD.

Cada afirmación de implementación debe acompañarse, cuando sea posible, de evidencia: archivo/clase/función, endpoint, modelo, migración, tabla, prueba automatizada, captura de comportamiento o referencia del entorno. Una conversación de ChatGPT por sí sola no demuestra que un requisito esté implementado.

---

# 14. Contraste preliminar con el respaldo PostgreSQL disponible

## 14.1 Fuente revisada

Se revisó una copia del esquema llamada `schema-v5_backup_20261202_115827(1).sql`, guardada en la biblioteca el 3 de diciembre de 2026. Es un respaldo de esquema, no una conexión en vivo a la base de datos actual. Por lo tanto, los puntos siguientes son observaciones para auditoría, no conclusiones sobre producción.

El respaldo incluye, entre otras, estas tablas: `accounts_usuario`, `accounts_alumno`, `accounts_instructor`, `accounts_externo`, `accounts_horarioclase`, `accounts_vinculoalumno`, `macro_eventos`, `actividades`, `asistencias_actividad`, `inscripciones_macro`, `folios`, `historial_xp`, `notificaciones`, `perfiles` y `solicitudes_expositor`.

## 14.2 Coincidencias útiles con el PRD

- `accounts_horarioclase` contiene materia, horario e instructor.
- `accounts_vinculoalumno` relaciona un alumno con un horario y tiene una restricción única por alumno, compatible con un vínculo actual único.
- `macro_eventos` y `actividades` representan la jerarquía de evento padre y actividades hijas.
- `inscripciones_macro` representa la inscripción a un evento padre y tiene unicidad por usuario y evento.
- `asistencias_actividad` tiene unicidad por usuario y actividad, lo que ayuda a evitar registros de asistencia duplicados.
- `folios` puede relacionarse con una actividad o un evento padre e incluye campos de revocación.
- `historial_xp` conserva movimientos de XP y tiene una clave de idempotencia.
- `notificaciones` soporta referencias a actividad y evento padre.
- `solicitudes_expositor` contiene actividad, usuario, tema propuesto, objetivo, experiencia y estado de revisión.

## 14.3 Diferencias o riesgos que requieren revisión de Fiscal y Backend

| Hallazgo en el respaldo | Necesidad funcional actual | Qué revisar |
|---|---|---|
| `estado_macro_evento` incluye `borrador`, `publicado`, `archivado` y `finalizado`, pero no `reclutando` ni `cancelado`. | El evento padre requiere `Reclutando` y `Cancelado`. | Migración/enumeración de estados y reglas de transición. No tratar `archivado` como sinónimo de `cancelado` sin decisión. |
| `estado_actividad` incluye `borrador`, `reclutando`, `publicada`, `en_curso`, `finalizada` y `cancelada`. | El PRD usa `Publicado`, `Finalizado` y `Cancelado`, además de estados de inscripción separados. | Mapear la nomenclatura actual con los estados funcionales y evitar mezclar estado de actividad con estado del miembro. |
| `tipo_actividad` contiene `Curso`, `Exposicion` y `Taller`; no aparece `Foro`. | La definición funcional establece `Curso`, `Taller` y `Foro`, siendo `Foro` el tipo oficial único conforme a DEC-016. | Revisar cómo normalizar o mapear los registros históricos con valor `Exposicion` sin reabrir la decisión funcional del catálogo. |
| `actividades` tiene `instructor_id` singular y campos `expositor_id` / `expositor_externo_id` con restricción de un expositor. | El producto contempla uno o más responsables y más de un expositor por actividad. | Evaluar relaciones intermedias de responsables y expositores, sin romper los datos existentes. |
| `actividades` contiene `puntos_xp` y `radio_geocerca_m` tiene un valor predeterminado de 50 m. | Cada actividad, independiente o hija de un evento padre, tiene una cantidad de XP individual configurada. El evento padre no distribuye XP global. Las geocercas de las actividades hijas son propias y parten del catálogo de sedes. | Verificar que `puntos_xp` represente los XP individuales de cada actividad, revisar el valor predeterminado del radio y comprobar que las geocercas no se hereden indebidamente entre padre e hija. |
| `macro_eventos` no muestra columnas de lugar, latitud, longitud, radio ni XP global. | El evento padre tiene ubicación unicamente de manera informativa, pero no maneja una bolsa de XP global para repartir entre sus actividades hijas. | Revisar si los datos de ubicación y geocerca están en otro módulo o si hacen falta campos/relaciones. No incorporar campos de XP global para el evento padre. |
| `inscripciones_macro` contiene `profesor_referencia_id`, pero no evidencia una fotografía completa de instructor, materia y horario. | La inscripción conserva el vínculo académico histórico completo. | Definir cómo persistir la fotografía histórica del vínculo y separar instructor académico de responsable/invitador. |
| `asistencias_actividad` reúne usuario, actividad, método, coordenadas y estado; no se observa una tabla independiente de inscripciones de actividad en este respaldo. | El producto separa reservación/inscripción de asistencia y usa varias vistas de un solo registro. | Verificar si la tabla actual combina responsabilidades que conviene separar lógica o físicamente. No crear duplicados. |
| `accounts_usuario` y `perfiles` aparecen como estructuras de identidad distintas; `perfiles.auth_user_id` es UUID mientras que `accounts_usuario.id` es bigint. | La identidad del usuario debe tener una fuente clara y relaciones consistentes. `Maestro` e `Instructor` corresponden al mismo rol funcional: `Instructor` (DEC-020). | Confirmar con Fiscal el destino y uso de la tabla `public.perfiles`, así como su relación definitiva con el usuario Django. |
| `actividades.macro_evento_id` usa `ON DELETE CASCADE`; notificaciones y solicitudes también tienen relaciones en cascada hacia actividad/evento. | El historial de cancelaciones, solicitudes, notificaciones, XP y folios debe conservarse. | Preferir cancelación lógica/estado, protección referencial y políticas de retención. Evitar el borrado físico de entidades con historial. |
| `folios` ya tiene `revocado_at` y `motivo_revocacion`. | Los folios se invalidan al cancelar, sin borrar su historial. | Reutilizar o ajustar la revocación para reflejar el motivo y el estado del evento/actividad. |
| `solicitudes_expositor` tiene unicidad por actividad y usuario. | Un miembro presenta una solicitud por actividad. | Verificar si se necesita permitir reenvío después de rechazo o si se conserva y actualiza la misma solicitud. |
| `accounts_horarioclase` tiene unicidad por instructor, materia y horario. | No debe duplicarse un bloque idéntico. | Confirmar además si se prohíben solapamientos horarios parciales. |

## 14.4 Recomendación de auditoría de esquema

Fiscal y Backend deberán revisar estos puntos antes de convertir los requisitos en migraciones o tickets. En particular, conviene asegurar:

- Estados alineados entre catálogo funcional, Django y PostgreSQL.
- Soporte para varios responsables y varios expositores.
- Separación lógica entre inscripción, asistencia y folio.
- Ubicación y geocerca del evento padre.
- XP global de evento padre y su cálculo.
- Fotografía histórica del vínculo académico.
- Registro general de asistencia del evento padre.
- Auditoría de correcciones y penalizaciones.
- Borrado lógico o protección de historial en relaciones con cascada.
- Integridad entre `accounts_usuario`, perfiles y cualquier proveedor de identidad externo.

---

# 15. Pendientes de definición

Estos puntos no deben bloquear la consolidación del PRD, pero deben resolverse antes de implementar el módulo correspondiente o cerrar los tickets técnicos.

| ID | Tema | Estado / Pendiente concreto | Referencia / Responsable |
|---|---|---|---|
| PD-001 | Anticipación de recordatorios | **CERRADO.** 24 horas antes para Eventos Padre y 1 hora antes para Talleres y Foros, con clave única anti-duplicados (`FR-143`). | Cerrado (Sección 6.13) |
| PD-002 | Convocatoria del evento padre | **CERRADO.** `Borrador` y `Reclutando` son etapas operativas previas administradas manualmente por cambio de estado de Super Admin; las fechas del padre son únicamente los días reales de ejecución. | Cerrado (Sección 6.3) |
| PD-003 | Geocerca del evento padre | **CERRADO (No aplica).** El Evento Padre tiene ubicación meramente informativa, sin geocerca ni validación GPS (`FR-021`, `FR-053`). | Cerrado (Secciones 6.3 y 6.6) |
| PD-004 | Cálculo XP y redondeo | **CERRADO (No aplica).** Se eliminó la distribución de XP global del Evento Padre; cada actividad define su XP individual (`FR-112`). | Cerrado (Sección 6.11) |
| PD-005 | XP global del evento | **CERRADO (No aplica).** El Evento Padre no otorga XP global; cada actividad define su XP individual (`FR-110`–`FR-112`). | Cerrado (Sección 6.11) |
| PD-006 | Tipos de actividad | **CERRADO.** `Foro` es el tipo oficial único; en PostgreSQL se conserva `'Exposicion'` en el ENUM mapeado 1:1 a `'foro'` en la API. | Cerrado (Sección 5.2) |
| PD-007 | Responsables múltiples | **CERRADO.** Cada actividad exige exactamente 1 `titular` (con `instructor_respaldo` obligatorio si es alumno) y admite 0 o más `colaboradores`; los permisos de listas específicas se rigen por las clases de cada instructor (`FR-041`, `FR-042`, `FR-090`). | Cerrado (Secciones 6.5 y 6.9) |
| PD-008 | Folio del evento padre | **CERRADO.** Formato oficial `UNIX-EV-{NUM_CONTROL}-{ID_EVENTO}-{5DIG}`, usando los primeros 8 caracteres hexadecimales en mayúsculas del UUID como `{ID_EVENTO}` (`FR-131`). | Cerrado (Sección 6.12) |
| PD-009 | Folio por cinco exposiciones | **CERRADO.** Formato oficial `UNIX-EXP5-{NUM_CONTROL}-{5DIG}`, exclusivo para `Alumno`, contando únicamente Foros y Talleres finalizados no cancelados (`FR-137`). | Cerrado (Sección 6.12) |
| PD-010 | Estado de exposiciones | **CERRADO.** Si participan varios alumnos expositores (hasta 10) en un Foro o Taller finalizado no cancelado, se acredita +1 exposición válida a cada alumno expositor que impartió la sesión (`FR-137`). | Cerrado (Sección 6.12) |
| PD-011 | Horarios | **CERRADO.** Solo se prohíben duplicados exactos `(instructor, materia, horario)`; se permiten horarios cruzados/solapados entre materias o grupos distintos (`FR-011`, `RN-049`). | Cerrado (Secciones 6.2 y 8) |
| PD-012 | Propagación al finalizar evento | **CERRADO.** Cierre selectivo con alerta de confirmación, cancelación de hijas en `Reclutando`, cierre de `Publicada`/`En curso` y preservación de la ventana de +24 h en Talleres y Foros (`FR-029.1`, `FR-095`). | Cerrado (Secciones 6.3 y 6.9) |
| PD-013 | Cancelación administrativa de curso | **CERRADO.** Super Admin puede cancelar un Curso en casos excepcionales con confirmación explícita y motivo obligatorio visible para contexto de los usuarios, sin aplicar `-195 XP` a quienes seguían en `Cursando` (`FR-109.4`, `RN-047`). | Cerrado (Secciones 6.10 y 8) |
| PD-014 | PIN | **CERRADO.** Fijo por actividad configurado por Super Admin (máx. 6 chars), visible solo a Super Admin/responsables/expositores aprobados, máx. 3 intentos en ventana de 15 min antes de disparar GPS (`FR-081`, `FR-084`). | Cerrado (Sección 6.9) |
| PD-015 | Cierre de evento padre | **CERRADO.** El Evento Padre no tiene validación GPS ni listas de asistencia general; su cierre aplica las reglas selectivas de `FR-029.1` y preserva la ventana de +24 h en Talleres y Foros (`FR-053`, `FR-095`). | Cerrado (Secciones 6.3, 6.6 y 6.9) |
| PD-016 | Penalización de inscripción al padre | **CERRADO.** El evento padre no otorga XP ni mantiene lista general de penalizaciones; se conserva `-195 XP` únicamente para cursos hijos que permanezcan en `Cursando` al cierre del evento (`FR-108`). | Cerrado (Secciones 6.10 y 6.11) |
| PD-017 | Reenvío de solicitud de expositor | **CERRADO.** Un alumno rechazado no puede volver a postularse a la misma actividad; ante error humano, Super Admin o un instructor responsable puede agregarlo manualmente dentro del tope de 10 (`RN-037`). | Cerrado (Sección 8) |
| PD-018 | Campos de solicitud | **CERRADO.** El formulario de postulación de expositor queda definitivo con 3 campos: tema propuesto, objetivo de la plática y experiencia relacionada (`FR-032`). | Cerrado (Sección 6.4) |
| PD-019 | Historial de expositores | **CERRADO.** El acceso operativo al PIN y a la lista general caduca al cerrarse la ventana de `+24 h` tras `fecha_fin`; después, el expositor conserva indefinidamente en solo lectura únicamente su propio historial personal sin datos de terceros (`FR-092`, `RN-046`). | Cerrado (Secciones 4.4, 6.9 y 8) |
| PD-020 | Nivel con XP negativo | **CERRADO.** Los saldos `< 0` se muestran en color rojo y el alumno conserva el nivel operativo **`Básico`** (estado de recuperación). | Cerrado (Sección 6.14) |
| PD-021 | Google Docs y otros recursos | **CERRADO.** Google Drive `/preview` (PDF, Word, Docs, imágenes) se completa por scroll/apertura; YouTube exige ≥ 70 % con omisión automática y reporte silencioso ante error real; enlaces externos (ej. Moodle) exigen clic (`FR-109.1`–`FR-109.3`, `RN-039`). | Cerrado (Secciones 6.10 y 8) |
| PD-022 | Integración de identidad | **CERRADO.** Rol canónico único `Instructor`, autenticación 100 % Django Auth + JWT; la tabla legada `public.perfiles` queda sin uso y sin privilegios de ejecución. | Cerrado (Sección 6.1) |
| PD-023 | Cancelación posterior a la acreditación | **CERRADO.** En Talleres/Foros se bloquea cancelar tras cerrar `+24 h`; en Cursos cancelados excepcionalmente quienes ya estaban en `Terminado` conservan su XP por defecto salvo anulación explícita por error administrativo. Toda corrección excepcional usa movimiento compensatorio de reversión en el historial inmutable de XP (`FR-114`, `RN-048`). | Cerrado (Secciones 6.11 y 8) |
| PD-024 | Evento sin actividades elegibles | **CERRADO (No aplica).** El evento padre no tiene XP global para distribuir entre actividades hijas (`FR-112`). | Cerrado (Sección 6.11) |
| PD-025 | Aprobación de externos por invitación | **CERRADO.** Un `Externo` que accede con enlace de un solo uso válido y envía su formulario en `Reclutando` se aprueba automáticamente dentro del tope de 10 expositores (Sección 6.15.2). | Cerrado (Sección 6.15) |

---

# 16. Riesgos funcionales y decisiones de protección

## 16.1 Borrado físico de información

La cancelación no equivale a eliminar. Borrar una actividad con inscripciones, folios, solicitudes, notificaciones o movimientos de XP puede destruir evidencia y dejar referencias inconsistentes. El camino normal será cambiar estado, invalidar folios y conservar historial.

## 16.2 Doble consecuencia de un curso incompleto

Para un curso hijo que permanece sin concluir (Por asistir o Cursando) al finalizar el evento padre, el alumno no acredita los XP individuales del curso y recibe -195 XP. Esta regla está confirmada, pero deberá explicarse claramente al usuario para evitar que parezca una deducción duplicada accidental.

- **Enlaces privados o caídos en cursos asíncronos:** Los recursos en YouTube o Google Drive configurados como privados o eliminados por terceros podrían impedir a un alumno terminar un curso hijo antes del cierre del Evento Padre. **Mitigación:** validación previa mediante vista previa embebida en el panel del Super Admin, instrucciones explícitas de configuración pública en el correo al instructor, omisión automática del requisito del 70 % ante códigos reales de error del reproductor de YouTube y registro silencioso de enlace roto para corrección administrativa.


## 16.3 Exposición de datos personales

Los instructores responsables del evento padre ven información agregada. Para comprobar la inscripción, un miembro puede proporcionar su folio o número de control a un instructor autorizado. Los expositores y otros instructores solo deben consultar los datos personales necesarios para su función.

## 16.4 Manipulación de asistencia

Como el instructor puede retirar una asistencia aunque las validaciones automáticas funcionaran, la acción debe quedar registrada y justificarse. La corrección no debe borrar el resultado automático original.

## 16.5 Duplicación de operaciones

Los procesos de XP, penalización, generación de folios y recordatorios deben contar con claves de idempotencia o mecanismos equivalentes para evitar duplicaciones al reintentar una petición o ejecutar dos veces un proceso programado.

## 16.6 Diferencia entre diseño y producción

Este PRD representa el comportamiento deseado. No se debe asumir que un requisito está disponible para alumnos o instructores hasta verificarlo en el entorno desplegado y revisar la evidencia técnica.

---

# 17. Hoja de ruta funcional sugerida para la auditoría

Esta sección no sustituye el plan de trabajo del equipo ni asigna tickets. Sirve para ordenar la comparación entre PRD y estado real.

1. **Identidad y vinculación académica:** confirmar lo que ya está en producción y la persistencia del vínculo histórico.
2. **Modelo de eventos y actividades:** revisar estados, tipos, responsables, expositores, ubicación y XP.
3. **Inscripciones y folios:** verificar unicidad, cupos, cancelaciones, folio padre y folios de hijas.
4. **Listas y asistencia:** confirmar permisos por clase/horario, lista general, PIN, geolocalización, corrección y cierres.
5. **Cursos:** validar módulos, bloques opcionales, vista previa embebida, scroll, 70 % en YouTube y contingencia por recurso roto.
6. **Gamificación:** verificar ledger, penalizaciones e idempotencia.
7. **Notificaciones:** validar generación programada, asociación a evento/actividad, lectura y prevención de duplicados.
8. **Paneles y experiencia:** contrastar vistas por rol y accesibilidad a datos sensibles.

La auditoría debe terminar con una matriz única de «requisito del PRD vs. evidencia de implementación», no con una lista de tareas inferida únicamente de conversaciones.

---

# 18. Control de cambios y decisiones recientes

| Fecha | Decisión consolidada |
|---|---|
| 2026-12-05 | La geocerca general del evento padre inicia en 150 m; el responsable podrá ajustarla después de pruebas. |
| 2026-12-05 | La inscripción al evento padre genera folio; al llegar la fecha/hora, el estado del miembro cambia a `Participando`, sin que eso equivalga automáticamente a asistencia física. |
| 2026-12-05 | El evento padre tendrá estado propio `Reclutando`; permite explorar oportunidades de expositor sin postulación general al evento. |
| 2026-12-05 | Las postulaciones de expositor se presentan en actividades hijas, como talleres y foros que acepten solicitudes. |
| 2026-12-05 | El evento padre tendrá registro general de participación y confirmación manual por instructor autorizado; no replicará las listas específicas por clase/horario de las actividades hijas. |
| 2026-12-05 | Se mantienen separados el XP de una actividad independiente y el XP global del evento padre. |
| 2026-12-05 | Las actividades hijas de un evento padre tienen igual peso; las canceladas salen del denominador y no generan penalización. |
| 2026-12-05 | La penalización definida es -195 XP para alumnos y se aplica una vez por actividad según las reglas del PRD. |
| 2026-12-05 | `Cancelado` se distingue de `Finalizado`; se conserva historial en lugar de borrar físicamente actividades con registros. |
| 2026-12-05 | Los videos de curso requieren al menos 70 % de reproducción; los enlaces externos solo se registran como visitados. |
| 2026-12-05 | El PIN se muestra a instructores responsables y expositores autorizados; los alumnos tienen tres intentos de geolocalización. |
| 2026-12-05 | La validación automática de actividades presenciales cierra a los 15 minutos; las correcciones se permiten hasta 24 horas después del fin programado. |
| 2026-12-05 | Los expositores solo apoyan la lista general y no acceden a listas específicas de instructor. |
| 2026-12-05 | El folio de actividad usa `UNIX-{NUM_CONTROL}-{ID_EVENTO}-{ID_ACTIVIDAD}-{AAA}` y permanece estable ante cambios de asistencia. |
| 2026-12-05 | Se genera un folio de logro para alumnos que completen cinco exposiciones válidas; el trámite de crédito continúa siendo físico. |
| 2026-12-05 | Las notificaciones no requieren tiempo real; se consultan al iniciar sesión, abrir la campana o actualizar la página. |
| 2026-12-06 | Se reemplaza XP global, geocerca de 150 m y listas generales del Evento Padre por XP individual por actividad, ubicación informativa y folio de inscripción del padre; se incorporan `Foro` como tipo único, campo `turno`, bloqueo por dificultad para alumnos y bypass para `Instructor`/`Externo`. |
| 2026-12-07 | Se retira el estado `archivado` en Eventos Padre; dificultad del padre es solo informativa; saldo XP `< 0` en rojo con nivel `Básico`; máx. 3 intentos de PIN y no re-postulación; formatos oficiales de los 3 folios (`UNIX-...`, `UNIX-EV-...`, `UNIX-EXP5-...`), recordatorios 24 h/1 h y enlace de un solo uso con auto-aprobación para `Externo`. |
| 2026-12-10 | Eliminación híbrida de cuenta propia (con bloqueo si alumno `< 0 XP`) y solo desactivación por Super Admin; cierre selectivo al finalizar Evento Padre con confirmación y preservación de +24 h; fechas de hijas acotadas al padre; vigencia/caducidad de enlaces en `Reclutando` y reglas de publicación parcial. |
| 2026-12-19 | Diseño modular ligero de cursos asíncronos (módulos y bloques opcionales con vista previa embebida, solo YouTube ≥ 70 % y Google Drive `/preview`, avance por scroll con fallback sin scroll, contingencia de recurso roto y tabla dedicada de progreso para Ola 3). |
| 2026-12-22 | Cierre de reglas de Ola 2: auto-inscripción al Evento Padre `Publicado` al reservar hija; separación «Mis clases» vs. modal selector de listas de responsables/cuenta propia con leyenda guía; secuencia PIN → 1 GPS automático + 2 manuales sin descontar por falta de permiso; segmentos de folio (`8 hex` mayúsculas e `IND`); disparo idempotente de XP y `-195 XP` al cierre de +24 h; portadas opcionales únicamente por URL sin subida de archivos. |
| 2026-12-22 | Cierre definitivo de todos los pendientes del PRD (0 abiertos): horarios cruzados permitidos en «Mis clases» (solo duplicados exactos bloqueados); formulario de expositor cerrado en 3 campos; corte de acceso del expositor a PIN y lista general tras `+24 h` (conservando solo historial personal permanente); cancelación administrativa excepcional de cursos con motivo obligatorio y sin `-195 XP` a `Cursando`; bloqueo de cancelación de Talleres/Foros tras cierre `+24 h` y reversiones compensatorias auditables en `historial_xp`; acción «Cambiar horario / lista» antes de `fecha_inicio` sin soltar cupo (bloqueada al iniciar) y PIN numérico obligatorio de 6 dígitos al publicar Talleres/Foros. |
| 2026-12-28 | Ola 3 (`DEC-046`): jerarquía completa en Cursos (`módulos → temas → subtemas opcionales → bloques`) con IDs estables, Markdown básico en línea y blindaje de `Terminado`; desmarcado de impartición efectiva dentro de `+24 h` para 5 exposiciones; penalización `-195 XP` en cursos hijos sin concluir (`Por asistir` o `Cursando`); y audiencia de recordatorio `1 h` incluyendo expositores aprobados. |

---

# 19. Glosario

| Término | Definición en Comunidad UNIX |
|---|---|
| Evento padre | Contenedor principal que agrupa actividades hijas. |
| Actividad hija | Curso, taller, foro u otro tipo de actividad dentro de un evento. |
| Reservación | Acción de apartar un cupo antes del inicio. |
| Participando | Estado de la inscripción al evento padre al llegar su fecha/hora; no demuestra por sí mismo presencia física. |
| Asistencia confirmada | Registro de presencia validado automáticamente o manualmente. |
| Instructor académico | Profesor y clase/horario con los que el alumno está vinculado. |
| Responsable de actividad | Instructor o persona autorizada para organizar/supervisar una actividad. |
| Invitador / promotor | Persona que canaliza al alumno a una actividad, cuando es diferente de su instructor académico. |
| Expositor | Alumno o externo con privilegio temporal aprobado para una actividad. |
| Lista general | Vista de asistencia para miembros no asignados a una lista específica, y espacio de apoyo del expositor. |
| Lista específica | Vista filtrada por instructor, materia y horario. |
| Folio | Código único y estable que permite verificar una inscripción, asistencia o logro. |
| Ledger / historial de XP | Registro inmutable de movimientos positivos, negativos y reversiones de XP. |
| Geocerca | Radio geográfico usado para validar proximidad al lugar de la actividad. |
| Cancelado | Estado de un evento o actividad que no se llevará a cabo como estaba previsto. |
| Finalizado | Estado de un evento o actividad que sí se llevó a cabo y concluyó. |

---

# 20. Cierre

Este documento consolida la visión funcional actual de Comunidad UNIX ITC y establece una base común para que Backend, Base de datos y Flutter trabajen sobre las mismas reglas.

La especificación se considera suficientemente madura para iniciar una revisión de equipo y una auditoría de implementación. No significa que todos los detalles técnicos estén cerrados ni que las funciones descritas ya existan en producción.

La siguiente etapa consiste en contrastar este PRD con los recursos reales de cada integrante, identificar qué está implementado y probado, localizar diferencias con el diseño y definir tickets únicamente después de resolver esas diferencias.

**Principio final:** ninguna regla pendiente debe convertirse en comportamiento de producción por interpretación individual. Las decisiones de producto deben quedar registradas y ser consistentes entre base de datos, Backend y Flutter.
