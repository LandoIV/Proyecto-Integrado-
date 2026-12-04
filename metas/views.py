from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.auditoria import auditar
from core.models import Delegacion, Usuario
from core.permisos import requiere_rol

from .forms import AjusteForm, AusenciaForm
from .models import Ajuste, AsignacionMeta, Ausencia, ItemMeta, Periodo


def periodo_desde_request(request):
    if request.GET.get("periodo"):
        return get_object_or_404(Periodo, pk=request.GET["periodo"])
    return Periodo.vigente(timezone.localdate()) or Periodo.objects.first()


def funcionarios_del_ambito(usuario, delegacion_id=None):
    qs = Usuario.objects.filter(rol=Usuario.Rol.FUNCIONARIO, is_active=True).select_related("cargo", "delegacion")
    if not usuario.ve_todas_las_delegaciones:
        return qs.filter(delegacion_id=usuario.delegacion_id)
    return qs.filter(delegacion_id=delegacion_id) if delegacion_id else qs


# ---------------------------------------------------------------- Configuración de metas por período
@requiere_rol("COORDINADOR")
def configurar(request):
    periodo = periodo_desde_request(request)
    delegacion_id = request.GET.get("delegacion") or None
    funcionarios = funcionarios_del_ambito(request.user, delegacion_id)
    totales = {}
    if periodo:
        totales = {f["funcionario"]: f for f in AsignacionMeta.objects.filter(periodo=periodo)
                   .values("funcionario").annotate(suma=Sum("ponderacion"), n=Count("id"))}
    filas = []
    for f in funcionarios:
        t = totales.get(f.pk, {"suma": Decimal("0"), "n": 0})
        filas.append({"f": f, "suma": (t["suma"] or 0) * 100, "n": t["n"], "completa": t["suma"] == Decimal("1")})
    return render(request, "metas/configurar.html", {
        "periodo": periodo, "periodos": Periodo.objects.all(), "delegaciones": Delegacion.objects.filter(activa=True),
        "filas": filas, "delegacion_id": delegacion_id,
        "completas": sum(1 for x in filas if x["completa"]), "items_activos": ItemMeta.objects.filter(activo=True).count(),
    })


def _leer_filas(request, items):
    """Lee la grilla de ítems del formulario de asignación y valida cada fila."""
    filas, errores = [], []
    for item in items:
        incluido = request.POST.get(f"incluir_{item.pk}") == "on"
        cant, pond = request.POST.get(f"cantidad_{item.pk}", "").strip(), request.POST.get(f"pond_{item.pk}", "").strip()
        fila = {"item": item, "incluir": incluido, "cantidad": cant, "pond": pond}
        if incluido:
            try:
                fila["cantidad_v"] = int(cant)
                fila["pond_v"] = Decimal(pond.replace(",", ".")) / 100
                if fila["cantidad_v"] <= 0:
                    errores.append(f"«{item}»: la meta debe ser mayor que cero.")
                if not (Decimal("0") < fila["pond_v"] <= 1):
                    errores.append(f"«{item}»: la ponderación debe estar entre 0 y 100 %.")
            except (ValueError, InvalidOperation):
                errores.append(f"«{item}»: ingrese números válidos en meta y ponderación.")
        filas.append(fila)
    return filas, errores


@requiere_rol("COORDINADOR")
def asignar(request, periodo_pk, funcionario_pk):
    periodo = get_object_or_404(Periodo, pk=periodo_pk)
    funcionario = get_object_or_404(Usuario, pk=funcionario_pk, rol=Usuario.Rol.FUNCIONARIO)
    items = ItemMeta.objects.filter(activo=True, cargos=funcionario.cargo_id) if funcionario.cargo_id else ItemMeta.objects.filter(activo=True)
    actuales = {a.item_id: a for a in AsignacionMeta.objects.filter(periodo=periodo, funcionario=funcionario)}
    pares = Usuario.objects.filter(rol=Usuario.Rol.FUNCIONARIO, is_active=True, cargo=funcionario.cargo_id,
                                   delegacion=funcionario.delegacion_id).exclude(pk=funcionario.pk)

    if request.method == "POST":
        if periodo.cerrado:
            raise PermissionDenied("El período está cerrado: sus metas no se pueden modificar.")
        filas, errores = _leer_filas(request, items)
        suma = sum((f["pond_v"] for f in filas if f["incluir"] and "pond_v" in f), Decimal("0"))
        if not errores and suma != Decimal("1"):
            errores.append(f"La suma de las ponderaciones es {suma * 100:.2f} %; debe ser exactamente 100 % (RN-001).")
        if not any(f["incluir"] for f in filas):
            errores.append("Seleccione al menos un ítem.")
        if not errores:
            destinatarios = [funcionario] + (list(pares) if request.POST.get("aplicar_pares") == "on" else [])
            with transaction.atomic():
                for dest in destinatarios:
                    AsignacionMeta.objects.filter(periodo=periodo, funcionario=dest).exclude(
                        item__in=[f["item"] for f in filas if f["incluir"]]).delete()
                    for f in filas:
                        if f["incluir"]:
                            AsignacionMeta.objects.update_or_create(
                                periodo=periodo, funcionario=dest, item=f["item"],
                                defaults={"cantidad": f["cantidad_v"], "ponderacion": f["pond_v"], "asignada_por": request.user})
                    auditar(request, "ASIGNAR_METAS", dest, entidad="Metas", periodo=periodo,
                            detalle="; ".join(f"{f['item']}={f['cantidad_v']}@{f['pond_v'] * 100:.0f}%" for f in filas if f["incluir"]))
            messages.success(request, f"Metas asignadas a {len(destinatarios)} funcionario(s) para {periodo}.")
            return redirect(f"/metas/?periodo={periodo.pk}")
        for e in errores:
            messages.error(request, e)
    else:
        filas = [{"item": i, "incluir": i.pk in actuales,
                  "cantidad": actuales[i.pk].cantidad if i.pk in actuales else "",
                  "pond": f"{actuales[i.pk].ponderacion * 100:.2f}".rstrip("0").rstrip(".") if i.pk in actuales else ""}
                 for i in items]
    return render(request, "metas/asignar.html", {"periodo": periodo, "funcionario": funcionario, "filas": filas, "pares": pares})


# ---------------------------------------------------------------- Ausencias (ajustan el semáforo)
@requiere_rol("DELEGADO", "COORDINADOR")
def ausencias(request):
    funcionarios = funcionarios_del_ambito(request.user)
    form = AusenciaForm(request.POST or None, funcionarios=funcionarios)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.registrada_por = request.user
        a.save()
        auditar(request, "REGISTRAR_AUSENCIA", a, entidad="Ausencia", funcionario=a.funcionario, tipo=a.tipo)
        messages.success(request, "Ausencia registrada: la meta esperada del semáforo se ajustó.")
        return redirect("metas:ausencias")
    lista = Ausencia.objects.filter(funcionario__in=funcionarios).select_related("funcionario")[:100]
    return render(request, "metas/ausencias.html", {"form": form, "lista": lista})


# ---------------------------------------------------------------- Felicitaciones y reclamos
@login_required
def ajustes(request):
    u = request.user
    if not (u.es_delegado or u.ve_todas_las_delegaciones):
        raise PermissionDenied
    funcionarios = funcionarios_del_ambito(u)
    form = None
    if u.es_delegado:  # solo el delegado informa felicitaciones y reclamos
        form = AjusteForm(request.POST or None, request.FILES or None, funcionarios=funcionarios,
                          initial={"periodo": Periodo.vigente(timezone.localdate())})
        if request.method == "POST" and form.is_valid():
            aj = form.save(commit=False)
            aj.registrado_por = u
            aj.save()
            auditar(request, "REGISTRAR_AJUSTE", aj, entidad="Ajuste", tipo=aj.tipo, funcionario=aj.funcionario)
            messages.success(request, f"{aj.get_tipo_display()} registrada con respaldo formal.")
            return redirect("metas:ajustes")
    lista = Ajuste.objects.filter(funcionario__in=funcionarios).select_related("funcionario", "periodo")[:100]
    return render(request, "metas/ajustes.html", {"form": form, "lista": lista})


@login_required
def ajuste_respaldo(request, pk):
    from django.http import FileResponse

    aj = get_object_or_404(Ajuste, pk=pk)
    u = request.user
    if not (u.ve_todas_las_delegaciones or (u.es_delegado and u.delegacion_id == aj.funcionario.delegacion_id)
            or u.pk == aj.funcionario_id):
        raise PermissionDenied
    return FileResponse(aj.respaldo.open("rb"), filename=f"respaldo-{aj.pk}.{aj.respaldo.name.rsplit('.', 1)[-1]}")
