"""
Carga un conjunto de datos de DEMOSTRACIÓN 100 % ficticio (nombres, RUT y teléfonos inventados) para presentar
el SGR: delegaciones, territorios, organizaciones, cargos, ítems, período vigente, usuarios de cada perfil,
metas, actividades, Tubo de compromisos, evidencias, ausencias y ajustes.

    python manage.py cargar_demo               # solo si la base está vacía
    python manage.py cargar_demo --reiniciar   # borra TODO y vuelve a cargar (solo con DEBUG=1)

La contraseña de los usuarios de demostración se toma de la variable DEMO_PASSWORD (archivo .env).
"""
import io
import os
import random
import secrets
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Cargo, Delegacion, Organizacion, Territorio, Usuario
from core.validadores import calcular_dv
from gestion.models import (Actividad, Compromiso, EstadoValidacion, Evidencia, HistorialCompromiso, SubtipoAtencion,
                            TipoAtencion)
from metas.models import Ajuste, AsignacionMeta, Ausencia, ItemMeta, Periodo, dias_habiles

DELEGACIONES = {
    "Avenida del Mar": ["Sector Faro", "Sector Playa", "Sector Costanera"],
    "Centro": ["Casco Histórico", "Sector Mercado", "Sector Estación"],
    "La Antena": ["Sector Alto", "Sector Quebrada", "Sector Mirador"],
    "Las Compañías": ["Compañía Alta", "Compañía Baja", "Sector Industrial"],
    "La Pampa": ["Pampa Norte", "Pampa Sur", "Sector Parque"],
    "Rural": ["Valle Interior", "Sector Caleta", "Sector Cerro"],
}

ITEMS = {
    "Atención de vecinos en delegación": "Consultas, orientación y ayudas atendidas presencialmente o por teléfono.",
    "Visitas a terreno": "Visitas a domicilios, sectores u organizaciones para levantar o resolver requerimientos.",
    "Reuniones con organizaciones comunitarias": "Reuniones con juntas de vecinos y organizaciones funcionales.",
    "Gestión de solicitudes y derivaciones": "Solicitudes ingresadas y derivadas a unidades municipales con seguimiento.",
    "Apoyo a postulación de proyectos y fondos": "Asesoría a organizaciones para postular a fondos concursables.",
    "Operativos y actividades comunitarias": "Operativos de salud, limpieza, seguridad u otras actividades masivas.",
}

# cargo -> [(ítem, meta del trimestre, ponderación)]
METAS_POR_CARGO = {
    "Gestor territorial": [("Visitas a terreno", 60, "0.40"), ("Reuniones con organizaciones comunitarias", 24, "0.25"),
                           ("Gestión de solicitudes y derivaciones", 40, "0.20"), ("Operativos y actividades comunitarias", 6, "0.15")],
    "Administrativo de atención": [("Atención de vecinos en delegación", 180, "0.50"),
                                   ("Gestión de solicitudes y derivaciones", 80, "0.35"),
                                   ("Operativos y actividades comunitarias", 4, "0.15")],
    "Encargado de organizaciones": [("Reuniones con organizaciones comunitarias", 36, "0.40"),
                                    ("Apoyo a postulación de proyectos y fondos", 12, "0.35"),
                                    ("Operativos y actividades comunitarias", 6, "0.25")],
}

TIPOS_ATENCION = {
    "Consulta": ["Subsidios y beneficios", "Registro Social de Hogares", "Trámites municipales"],
    "Solicitud": ["Luminaria", "Poda de árboles", "Retiro de escombros", "Bacheo y veredas"],
    "Derivación": ["Desarrollo comunitario", "Obras municipales", "Aseo y ornato"],
}

NOMBRES = ["Camila", "Matías", "Valentina", "Benjamín", "Antonia", "Vicente", "Catalina", "Tomás", "Fernanda", "Joaquín",
           "Javiera", "Diego", "Constanza", "Felipe", "Daniela", "Sebastián", "Francisca", "Ignacio", "Paula", "Cristóbal",
           "Josefa", "Martín", "Isidora", "Lucas", "Florencia", "Nicolás", "Trinidad", "Gabriel"]
APELLIDOS = ["Rojas", "Muñoz", "Díaz", "Pérez", "Soto", "Contreras", "Silva", "Martínez", "Sepúlveda", "Morales",
             "Rodríguez", "López", "Fuentes", "Hernández", "Torres", "Araya", "Flores", "Espinoza", "Valenzuela", "Castillo",
             "Tapia", "Reyes", "Gutiérrez", "Castro", "Pizarro", "Álvarez", "Vásquez", "Sánchez"]
VECINOS = ["Rosa Aguilera", "Juan Carrasco", "Marta Olivares", "Luis Bravo", "Elena Cortés", "Pedro Navarro", "Gloria Vega",
           "Héctor Salinas", "Ana Riquelme", "Jorge Cáceres", "Teresa Molina", "Raúl Jara", "Silvia Lagos", "Manuel Ortiz",
           "Patricia Ramírez", "Carlos Figueroa", "Inés Gallardo", "Óscar Peña", "Lidia Cárdenas", "Ramón Bustos"]

ACCIONES = {
    "Atención de vecinos en delegación": [("Consulta por subsidio habitacional", "Orientación y entrega de requisitos"),
                                          ("Consulta por Registro Social de Hogares", "Actualización guiada del registro"),
                                          ("Solicitud de certificado de residencia", "Emisión y entrega del certificado")],
    "Visitas a terreno": [("Visita por luminaria apagada en pasaje", "Verificación en terreno y reporte a alumbrado"),
                          ("Visita a adulto mayor que vive solo", "Visita domiciliaria y derivación a social"),
                          ("Revisión de microbasural en sitio eriazo", "Registro fotográfico y solicitud de retiro")],
    "Reuniones con organizaciones comunitarias": [("Reunión con junta de vecinos", "Reunión de planificación de proyectos"),
                                                  ("Asamblea de comité de seguridad", "Acuerdos sobre alarmas comunitarias"),
                                                  ("Reunión con club de adulto mayor", "Coordinación de actividades del mes")],
    "Gestión de solicitudes y derivaciones": [("Solicitud de poda de árbol", "Ingreso y derivación a Aseo y Ornato"),
                                              ("Solicitud de reparación de vereda", "Derivación a Obras con seguimiento"),
                                              ("Solicitud de retiro de escombros", "Coordinación de camión municipal")],
    "Apoyo a postulación de proyectos y fondos": [("Asesoría para fondo vecinal", "Revisión de formulario y presupuesto"),
                                                  ("Apoyo a postulación de fondo deportivo", "Armado de carpeta de postulación")],
    "Operativos y actividades comunitarias": [("Operativo de salud en sede vecinal", "Coordinación y atención de vecinos"),
                                              ("Operativo de limpieza de quebrada", "Ejecución con cuadrilla y vecinos")],
}


def rut(cuerpo: int) -> str:
    return f"{cuerpo}-{calcular_dv(str(cuerpo))}"


def telefono(rnd) -> str:
    return f"+569{rnd.randint(10000000, 99999999)}"


def imagen_demo(texto: str, color: str) -> bytes:
    """Fotografía de muestra generada (no hay fotos reales en la demostración)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (640, 480), color)
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 620, 460], outline="white", width=4)
    d.text((40, 40), "EVIDENCIA DE DEMOSTRACIÓN", fill="white")
    d.text((40, 70), texto[:60], fill="white")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def trimestre_actual(hoy: date):
    q = (hoy.month - 1) // 3
    inicio = date(hoy.year, q * 3 + 1, 1)
    fin = (date(hoy.year + (q == 3), (q * 3 + 3) % 12 + 1, 1)) - timedelta(days=1)
    return f"T{q + 1} {hoy.year}", inicio, fin


class Command(BaseCommand):
    help = "Carga datos de demostración ficticios para presentar el SGR."

    def add_arguments(self, parser):
        parser.add_argument("--reiniciar", action="store_true", help="Borra todos los datos antes de cargar (solo DEBUG).")

    def handle(self, *args, **opciones):
        if Delegacion.objects.exists():
            if not opciones["reiniciar"]:
                raise CommandError("La base ya tiene datos. Use --reiniciar para borrarlos y cargar la demostración.")
            if not settings.DEBUG:
                raise CommandError("--reiniciar solo se permite con DJANGO_DEBUG=1 (nunca en producción).")
            call_command("flush", interactive=False, verbosity=0)
        clave = os.environ.get("DEMO_PASSWORD")
        generada = not clave
        clave = clave or secrets.token_urlsafe(10) + "a1"
        self.rnd = random.Random(2026)
        self.hoy = timezone.localdate()
        with transaction.atomic():
            self._cargar(clave)
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
        self.stdout.write(self._resumen())
        if generada:
            self.stdout.write(self.style.WARNING(f"DEMO_PASSWORD no estaba definida; contraseña generada: {clave}"))
        else:
            self.stdout.write("Contraseña de todos los usuarios demo: la definida en DEMO_PASSWORD (.env).")

    # ------------------------------------------------------------------ carga
    def _cargar(self, clave):
        rnd = self.rnd
        cargos = {n: Cargo.objects.create(nombre=n) for n in METAS_POR_CARGO}
        items = {n: ItemMeta.objects.create(nombre=n, descripcion=d) for n, d in ITEMS.items()}
        for cargo, metas in METAS_POR_CARGO.items():
            for nombre_item, _, _ in metas:
                items[nombre_item].cargos.add(cargos[cargo])
        for tipo, subtipos in TIPOS_ATENCION.items():
            t = TipoAtencion.objects.create(nombre=tipo)
            for s in subtipos:
                SubtipoAtencion.objects.create(tipo=t, nombre=s)
        self.subtipos = list(SubtipoAtencion.objects.all())

        nombre, inicio, fin = trimestre_actual(self.hoy)
        self.periodo = Periodo.objects.create(nombre=nombre, fecha_inicio=inicio, fecha_fin=fin)
        anterior_fin = inicio - timedelta(days=1)
        _, ant_ini, _ = trimestre_actual(anterior_fin)
        Periodo.objects.create(nombre=trimestre_actual(anterior_fin)[0], fecha_inicio=ant_ini, fecha_fin=anterior_fin, cerrado=True)

        def usuario(cuerpo, rol, delegacion=None, cargo=None):
            nom, ape = rnd.choice(NOMBRES), f"{rnd.choice(APELLIDOS)} {rnd.choice(APELLIDOS)}"
            u = Usuario(username=rut(cuerpo), first_name=nom, last_name=ape, rol=rol, delegacion=delegacion, cargo=cargo,
                        email=f"{nom.lower()}.{cuerpo}@demo.sgr.local".translate(str.maketrans("áéíóúñ", "aeioun")),
                        telefono=telefono(rnd), debe_cambiar_password=False)
            u.set_password(clave)
            u.save()
            return u

        self.admin = usuario(11111111, Usuario.Rol.ADMINISTRADOR)
        self.admin.is_staff = self.admin.is_superuser = True
        self.admin.first_name, self.admin.last_name = "Administrador", "SGR"
        self.admin.save()
        self.coordinador = usuario(12345678, Usuario.Rol.COORDINADOR)
        self.coordinador.first_name, self.coordinador.last_name = "Carolina", "Muñoz Fuentes"
        self.coordinador.save()

        perfiles = [1.30, 1.12, 0.62, 1.22, 0.98, 0.45, 1.26, 1.05, 0.85]  # ritmo relativo de cada funcionario
        self.funcionarios, self.delegados = [], {}
        base_rut, n = 15000000, 0
        for i, (nom_del, territorios) in enumerate(DELEGACIONES.items()):
            d = Delegacion.objects.create(nombre=nom_del, direccion=f"Calle Principal {100 + i * 37}")
            terrs = [Territorio.objects.create(delegacion=d, nombre=t) for t in territorios]
            for j, t in enumerate(terrs):
                Organizacion.objects.create(nombre=f"Junta de Vecinos {t.nombre}", tipo=Organizacion.Tipo.JJVV, territorio=t,
                                            socios_activos=rnd.randint(40, 220), numero_registro=f"PJ-{1000 + i * 10 + j}",
                                            verificada=True)
                Organizacion.objects.create(nombre=f"Club de Adulto Mayor {t.nombre}", tipo=Organizacion.Tipo.ADULTO_MAYOR,
                                            territorio=t, socios_activos=rnd.randint(15, 60))
            delegado = usuario(13000000 + i * 111111, Usuario.Rol.DELEGADO, d)
            self.delegados[d.pk] = delegado
            for cargo in cargos.values():
                n += 1
                f = usuario(base_rut + n * 98765, Usuario.Rol.FUNCIONARIO, d, cargo)
                f.ritmo = perfiles[(n - 1) % len(perfiles)]
                f.territorios = terrs
                self.funcionarios.append(f)

        # Metas del período vigente y del anterior (cerrado)
        for p in Periodo.objects.all():
            for f in self.funcionarios:
                for nombre_item, cantidad, pond in METAS_POR_CARGO[f.cargo.nombre]:
                    AsignacionMeta.objects.create(periodo=p, funcionario=f, item=items[nombre_item], cantidad=cantidad,
                                                  ponderacion=Decimal(pond), asignada_por=self.coordinador)

        self.items = items
        self._actividades()
        self._compromisos()
        self._ausencias_y_ajustes()

    def _dias_habiles_pasados(self):
        dias, d = [], self.periodo.fecha_inicio
        while d <= min(self.hoy, self.periodo.fecha_fin):
            if d.weekday() < 5:
                dias.append(d)
            d += timedelta(days=1)
        return dias

    def _actividades(self):
        rnd, hoy = self.rnd, self.hoy
        dias = self._dias_habiles_pasados()
        if not dias:
            return
        fraccion = Decimal(len(dias)) / Decimal(self.periodo.dias_totales)
        lunes = hoy - timedelta(days=hoy.weekday())
        nuevas = []
        for f in self.funcionarios:
            delegado = self.delegados[f.delegacion_id]
            orgs = list(Organizacion.objects.filter(territorio__delegacion=f.delegacion_id))
            por_dia = {}

            def dia_libre(desde=None):
                candidatos = [d for d in dias if por_dia.get(d, 0) < 6 and (desde is None or d >= desde)]
                if not candidatos:
                    return None
                d = rnd.choice(candidatos)
                por_dia[d] = por_dia.get(d, 0) + 1
                return d

            for nombre_item, cantidad, _ in METAS_POR_CARGO[f.cargo.nombre]:
                item = self.items[nombre_item]
                objetivo = int(round(float(cantidad * fraccion) * f.ritmo * rnd.uniform(0.9, 1.08)))
                for k in range(objetivo):
                    d = dia_libre()
                    if d is None:
                        break
                    estado = EstadoValidacion.APROBADA if d < lunes else EstadoValidacion.PENDIENTE
                    nuevas.append(self._actividad(f, item, d, estado, delegado, orgs))
                # Registros que NO suman: coordinaciones, sin teléfono, usuario delegado, rechazados u observados
                for motivo in ("coordinacion", "sin_contacto", "rechazada", "antecedentes"):
                    if rnd.random() < 0.7:
                        d = dia_libre()
                        if d:
                            nuevas.append(self._actividad(f, item, d, EstadoValidacion.APROBADA, delegado, orgs, motivo))
        Actividad.objects.bulk_create(nuevas, batch_size=500)
        creadas = list(Actividad.objects.filter(codigo__isnull=True))
        for a in creadas:
            a.codigo = f"ACT-{a.fecha:%Y}-{a.pk:06d}"
        Actividad.objects.bulk_update(creadas, ["codigo"], batch_size=500)

    def _actividad(self, f, item, d, estado, delegado, orgs, motivo=""):
        rnd = self.rnd
        desc, accion = rnd.choice(ACCIONES[item.nombre])
        a = Actividad(funcionario=f, fecha=d, item=item, descripcion=desc, accion=accion, estado=estado,
                      contacto_nombre=rnd.choice(VECINOS), contacto_telefono=telefono(rnd),
                      subtipo=rnd.choice(self.subtipos), organizacion=rnd.choice(orgs) if "Reuni" in item.nombre else None)
        if motivo == "coordinacion":
            a.naturaleza, a.accion = Actividad.Naturaleza.COORDINACION, "Coordinación previa (llamadas y correos)"
        elif motivo == "sin_contacto":
            a.contacto_telefono = ""
        elif motivo == "rechazada":
            a.estado, a.observacion_validacion = EstadoValidacion.RECHAZADA, "Actividad duplicada con un registro anterior."
        elif motivo == "antecedentes":
            a.estado, a.observacion_validacion = EstadoValidacion.ANTECEDENTES, "Adjunte la lista de asistencia o una foto."
        if a.estado != EstadoValidacion.PENDIENTE:
            a.validado_por = delegado
            a.validado_en = timezone.make_aware(datetime.combine(min(d + timedelta(days=2), self.hoy), time(10, 0)))
        return a

    def _compromisos(self):
        rnd, hoy = self.rnd, self.hoy
        colores = ["#3d6b8c", "#5b7f3a", "#8c5b3d", "#6b3d8c"]
        n_evid = 0
        for f in self.funcionarios:
            for k in range(rnd.randint(6, 9)):
                desc, _ = rnd.choice(ACCIONES[rnd.choice(list(ACCIONES))])
                solicitud = self.periodo.fecha_inicio + timedelta(days=rnd.randint(0, max(0, (hoy - self.periodo.fecha_inicio).days)))
                plazo = solicitud + timedelta(days=rnd.randint(5, 30))
                if plazo < hoy:
                    estado = rnd.choices([Compromiso.Estado.REALIZADO, Compromiso.Estado.EN_PROCESO, Compromiso.Estado.PENDIENTE],
                                         weights=[70, 18, 12])[0]
                else:
                    estado = rnd.choice([Compromiso.Estado.INGRESADO, Compromiso.Estado.PENDIENTE, Compromiso.Estado.EN_PROCESO])
                vecino = rnd.choice(VECINOS)
                c = Compromiso(delegacion_id=f.delegacion_id, fecha_solicitud=solicitud, descripcion=desc,
                               origen=rnd.choice([Compromiso.Origen.EXTERNO] * 3 + [Compromiso.Origen.INTERNO]),
                               solicitante_nombre=vecino, solicitante_rut=rut(rnd.randint(5000000, 22000000)),
                               solicitante_telefono=telefono(rnd), territorio=rnd.choice(f.territorios), responsable=f,
                               fecha_compromiso=plazo, area_apoyo=rnd.choice(["", "Aseo y Ornato", "Obras", "Desarrollo comunitario"]),
                               estado=estado, creado_por=f)
                if estado == Compromiso.Estado.REALIZADO:
                    c.fecha_realizado = min(plazo, hoy - timedelta(days=1))
                    c.item = self.items["Gestión de solicitudes y derivaciones"] if "Solicitud" in desc else None
                    c.observaciones = "Gestión finalizada e informada al vecino."
                    if rnd.random() < 0.75:
                        c.estado_validacion, c.validado_por = EstadoValidacion.APROBADA, self.delegados[f.delegacion_id]
                        c.validado_en = timezone.now()
                elif estado == Compromiso.Estado.EN_PROCESO:
                    c.observaciones = "En coordinación con la unidad municipal correspondiente."
                c.save()
                HistorialCompromiso.objects.create(compromiso=c, usuario=f, estado_nuevo=Compromiso.Estado.INGRESADO,
                                                   observacion="Ingreso al Tubo")
                if estado != Compromiso.Estado.INGRESADO:
                    HistorialCompromiso.objects.create(compromiso=c, usuario=f, estado_anterior=Compromiso.Estado.INGRESADO,
                                                       estado_nuevo=estado, observacion=c.observaciones[:250])
                if estado in (Compromiso.Estado.REALIZADO, Compromiso.Estado.EN_PROCESO) and rnd.random() < 0.6:
                    n_evid += 1
                    ev = Evidencia(compromiso=c, nombre_original=f"foto_terreno_{n_evid}.jpg", descripcion="Registro en terreno",
                                   subida_por=f)
                    ev.archivo.save(f"demo_{n_evid}.jpg", ContentFile(imagen_demo(c.descripcion, colores[n_evid % 4])), save=True)
        # Algunas evidencias en actividades recientes
        for a in Actividad.objects.filter(estado=EstadoValidacion.PENDIENTE).order_by("?")[:25]:
            n_evid += 1
            ev = Evidencia(actividad=a, nombre_original=f"foto_{n_evid}.jpg", descripcion="Foto de la actividad", subida_por=a.funcionario)
            ev.archivo.save(f"demo_{n_evid}.jpg", ContentFile(imagen_demo(a.descripcion, colores[n_evid % 4])), save=True)

    def _ausencias_y_ajustes(self):
        p, hoy = self.periodo, self.hoy
        con_licencia, con_vacaciones = self.funcionarios[2], self.funcionarios[7]
        inicio_lic = p.fecha_inicio + timedelta(days=30)
        Ausencia.objects.create(funcionario=con_licencia, tipo=Ausencia.Tipo.LICENCIA, desde=inicio_lic,
                                hasta=inicio_lic + timedelta(days=9), observacion="Licencia médica (dato ficticio)",
                                registrada_por=self.delegados[con_licencia.delegacion_id])
        Ausencia.objects.create(funcionario=con_vacaciones, tipo=Ausencia.Tipo.VACACIONES, desde=p.fecha_inicio + timedelta(days=14),
                                hasta=p.fecha_inicio + timedelta(days=20), registrada_por=self.delegados[con_vacaciones.delegacion_id])
        for f, tipo, desc, medio in [
            (self.funcionarios[0], Ajuste.Tipo.FELICITACION, "Felicitación de junta de vecinos por gestión de luminarias", "Correo al delegado"),
            (self.funcionarios[5], Ajuste.Tipo.RECLAMO, "Reclamo por compromiso no informado al vecino", "Libro de observaciones"),
        ]:
            aj = Ajuste(funcionario=f, periodo=p, tipo=tipo, fecha=min(hoy, p.fecha_fin) - timedelta(days=10), descripcion=desc,
                        medio=medio, registrado_por=self.delegados[f.delegacion_id])
            aj.respaldo.save("respaldo.jpg", ContentFile(imagen_demo(desc, "#555555")), save=True)

    def _resumen(self):
        filas = [
            ("Administrador", self.admin.username),
            ("Coordinador", self.coordinador.username),
        ]
        for d_id, u in list(self.delegados.items())[:2]:
            filas.append((f"Delegado · {u.delegacion}", u.username))
        for f in self.funcionarios[:3]:
            filas.append((f"Funcionario · {f.cargo} · {f.delegacion}", f.username))
        ancho = max(len(a) for a, _ in filas)
        texto = "\nUsuarios de demostración (ingreso con RUT):\n"
        texto += "\n".join(f"  {a.ljust(ancho)}  {b}" for a, b in filas)
        texto += (f"\n  ... {len(self.funcionarios)} funcionarios y {len(self.delegados)} delegados en total."
                  f"\nPeríodo vigente: {self.periodo.nombre} · {Actividad.objects.count()} actividades · "
                  f"{Compromiso.objects.count()} compromisos · {Evidencia.objects.count()} evidencias\n")
        return texto
