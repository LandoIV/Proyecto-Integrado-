# SGR · Sistema de Gestión de Resultados

Sistema web y app móvil (PWA instalable) para planificar, registrar, validar y medir la gestión de los
funcionarios de las Delegaciones Municipales: metas por período, registro de actividades, Tubo de
compromisos, evidencias, dashboard con semáforo y perfiles Coordinador, Delegado y Funcionario.

**Tecnología:** Python 3.13 · Django 5.2 · PostgreSQL 16 (SQLite solo en desarrollo) · Bootstrap 5 · Chart.js 4 ·
Gunicorn + Nginx · Docker.

## Puesta en marcha local (Windows, macOS o Linux)

Los comandos de esta sección son para PowerShell en Windows. En Linux o macOS, use `source .venv/bin/activate` y `cp` en lugar de `copy`.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # luego edite DJANGO_SECRET_KEY y DEMO_PASSWORD
python manage.py migrate
python manage.py cargar_demo  # datos 100 % ficticios para presentar
python manage.py runserver
```

- Web: http://127.0.0.1:8000.
- App móvil: http://127.0.0.1:8000/m/. Desde el celular use "Agregar a pantalla de inicio".

Los usuarios de demostración ingresan con su RUT y la contraseña definida en `DEMO_PASSWORD`. El comando
`cargar_demo` imprime los RUT de cada perfil.

## Con Docker y PostgreSQL

```powershell
docker compose up --build
docker compose exec web python manage.py cargar_demo
```

## Producción en AWS

La arquitectura de producción usa:

- **EC2:** Ubuntu con Gunicorn y Nginx.
- **RDS:** PostgreSQL.
- **S3:** respaldos.

Los pasos están en el Manual de Instalación (`docs/`), y los archivos de configuración en `deploy/`.

## Pruebas

```powershell
python manage.py test                                         # 76 pruebas automatizadas
python pruebas/carga.py --url http://127.0.0.1:8001 --usuarios 10 25 50
python manage.py check --deploy                               # con DJANGO_DEBUG=0 y DJANGO_HTTPS=1
```

## Estructura

| Carpeta | Contenido |
|---|---|
| `core/` | Usuarios (login por RUT), roles, delegaciones, mantenedores, auditoría y seguridad |
| `metas/` | Períodos, ítems, asignación de metas, ausencias, felicitaciones/reclamos y cálculo del semáforo |
| `gestion/` | Actividades, reglas del cliente, validación, Tubo de compromisos y evidencias |
| `panel/` | Dashboards, app móvil (PWA), manifiesto y service worker |
| `deploy/` | Nginx, systemd, respaldo, despliegue y restauración (runbooks del Plan de Mantención) |
| `.github/` | Integración continua (pruebas sobre PostgreSQL 16, pip-audit) y Dependabot |
| `pruebas/` | Prueba de carga y resultados |
