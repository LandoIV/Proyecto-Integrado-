# Notas de versión del SGR

El formato sigue el versionado semántico (MAYOR.MENOR.CORRECCIÓN). Cada versión indica las novedades para
los usuarios, las correcciones, los cambios de seguridad y las acciones requeridas. Ver el Plan de Mantención
(`docs/plan_mantencion.html`, sección 6).

## [1.0.0] · 2026-12-04

### Novedades
- Metas por período y asignación de metas ponderadas por funcionario.
- Registro y validación de actividades con las reglas del cliente.
- Tubo de compromisos con búsqueda dinámica y evidencias.
- Dashboards con semáforo para los perfiles Coordinador, Delegado y Funcionario.
- App móvil instalable (PWA) para compromisos y evidencias desde terreno.
- Auditoría, exportación a CSV, recuperación de contraseña y cambio obligatorio en el primer ingreso.

### Seguridad
- Pillow se actualizó de 11.3.0 a 13.0.0, lo que corrige 76 vulnerabilidades conocidas informadas por `pip-audit`.
- Se agregó verificación de integridad (SRI) a todos los recursos cargados desde la CDN.
- La política de seguridad de contenido (CSP) no permite scripts en línea.

### Acciones requeridas
- Ninguna: es la primera versión.
