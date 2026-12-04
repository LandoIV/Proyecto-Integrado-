from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .auditoria import auditar
from .forms import CambioPasswordForm, FormularioBootstrapMixin, LoginForm, UsuarioForm, generar_password_temporal
from .mantenedores import MANTENEDORES
from .models import RegistroAuditoria, Usuario
from .permisos import requiere_rol


# ---------------------------------------------------------------- Autenticación
def _clave_intentos(request, rut):
    return f"login:{rut}:{request.META.get('REMOTE_ADDR', '')}"


class IngresoView(LoginView):
    template_name = "core/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        from .validadores import normalizar_rut

        clave = _clave_intentos(request, normalizar_rut(request.POST.get("username", "")))
        if cache.get(clave, 0) >= settings.LOGIN_MAX_INTENTOS:
            messages.error(request, f"Demasiados intentos fallidos. Espere {settings.LOGIN_BLOQUEO_MINUTOS} minutos.")
            auditar(request, "LOGIN_BLOQUEADO", entidad="Sesión", rut=request.POST.get("username", ""))
            return self.get(request, *args, **kwargs)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        from .validadores import normalizar_rut

        rut = normalizar_rut(self.request.POST.get("username", ""))
        clave = _clave_intentos(self.request, rut)
        cache.set(clave, cache.get(clave, 0) + 1, settings.LOGIN_BLOQUEO_MINUTOS * 60)
        auditar(self.request, "LOGIN_FALLIDO", entidad="Sesión", rut=rut)
        return super().form_invalid(form)

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        cache.delete(_clave_intentos(self.request, form.get_user().username))
        auditar(self.request, "LOGIN", form.get_user(), entidad="Sesión")
        return respuesta


class SalidaView(LogoutView):
    pass


@login_required
def cambiar_password(request):
    form = CambioPasswordForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        usuario.debe_cambiar_password = False
        usuario.save(update_fields=["debe_cambiar_password"])
        update_session_auth_hash(request, usuario)
        auditar(request, "CAMBIO_PASSWORD", usuario, entidad="Usuario")
        messages.success(request, "Contraseña actualizada correctamente.")
        return redirect("panel:inicio")
    return render(request, "core/cambiar_password.html", {"form": form, "obligatorio": request.user.debe_cambiar_password})


# ---------------------------------------------------------------- Usuarios
@requiere_rol("COORDINADOR")
def usuarios_lista(request):
    q = request.GET.get("q", "").strip()
    usuarios = Usuario.objects.select_related("delegacion", "cargo")
    if q:
        usuarios = usuarios.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    if request.GET.get("delegacion"):
        usuarios = usuarios.filter(delegacion_id=request.GET["delegacion"])
    pagina = Paginator(usuarios, 25).get_page(request.GET.get("page"))
    from .models import Delegacion

    return render(request, "core/usuarios_lista.html", {"pagina": pagina, "q": q, "delegaciones": Delegacion.objects.all()})


@requiere_rol("COORDINADOR")
def usuario_form(request, pk=None):
    instancia = get_object_or_404(Usuario, pk=pk) if pk else None
    if instancia and instancia.es_admin and not request.user.es_admin:
        raise PermissionDenied
    form = UsuarioForm(request.POST or None, instance=instancia, usuario_actual=request.user)
    if request.method == "POST" and form.is_valid():
        usuario = form.save(commit=False)
        temporal = None
        if instancia is None:
            temporal = generar_password_temporal()
            usuario.set_password(temporal)
            usuario.debe_cambiar_password = True
        usuario.save()
        auditar(request, "CREAR" if instancia is None else "EDITAR", usuario, entidad="Usuario", rol=usuario.rol)
        if temporal:
            # La contraseña temporal se muestra una sola vez y no queda almacenada en texto plano.
            return render(request, "core/usuario_creado.html", {"usuario": usuario, "temporal": temporal})
        messages.success(request, "Usuario actualizado.")
        return redirect("core:usuarios")
    return render(request, "core/usuario_form.html", {"form": form, "instancia": instancia})


@requiere_rol("COORDINADOR")
@require_POST
def usuario_restablecer(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if usuario.es_admin and not request.user.es_admin:
        raise PermissionDenied
    temporal = generar_password_temporal()
    usuario.set_password(temporal)
    usuario.debe_cambiar_password = True
    usuario.save()
    auditar(request, "RESTABLECER_PASSWORD", usuario, entidad="Usuario")
    return render(request, "core/usuario_creado.html", {"usuario": usuario, "temporal": temporal, "restablecida": True})


# ---------------------------------------------------------------- Mantenedores genéricos
def _mantenedor(request, slug):
    m = MANTENEDORES.get(slug)
    if m is None:
        raise Http404
    if not (request.user.es_admin or request.user.rol in m.roles):
        raise PermissionDenied
    return m


def _form_clase(m):
    widgets = {c: forms.DateInput(attrs=a, format="%Y-%m-%d") for c, a in m.widgets.items()}
    return forms.modelform_factory(m.model, form=type("F", (FormularioBootstrapMixin, forms.ModelForm), {}),
                                   fields=m.campos, widgets=widgets)


@login_required
def mantenedor_lista(request, slug):
    m = _mantenedor(request, slug)
    qs = m.model.objects.all()
    q = request.GET.get("q", "").strip()
    if q and m.busqueda:
        filtro = Q()
        for campo in m.busqueda:
            filtro |= Q(**{f"{campo}__icontains": q})
        qs = qs.filter(filtro)
    pagina = Paginator(qs, 25).get_page(request.GET.get("page"))
    filas = [(obj, [_valor(obj, c) for c in m.columnas]) for obj in pagina]
    encabezados = [m.model._meta.get_field(c).verbose_name.capitalize() for c in m.columnas]
    return render(request, "core/mantenedor_lista.html",
                  {"m": m, "pagina": pagina, "filas": filas, "encabezados": encabezados, "q": q})


def _valor(obj, campo):
    valor = getattr(obj, f"get_{campo}_display", None)
    valor = valor() if callable(valor) else getattr(obj, campo)
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    return valor if valor not in (None, "") else "—"


@login_required
def mantenedor_form(request, slug, pk=None):
    m = _mantenedor(request, slug)
    instancia = get_object_or_404(m.model, pk=pk) if pk else None
    form = _form_clase(m)(request.POST or None, instance=instancia)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        auditar(request, "CREAR" if instancia is None else "EDITAR", obj, entidad=m.titulo, nombre=str(obj))
        messages.success(request, f"Registro «{obj}» guardado.")
        return redirect("core:mantenedor", slug=slug)
    return render(request, "core/mantenedor_form.html", {"m": m, "form": form, "instancia": instancia})


@login_required
def mantenedor_eliminar(request, slug, pk):
    m = _mantenedor(request, slug)
    obj = get_object_or_404(m.model, pk=pk)
    if request.method == "POST":
        try:
            nombre = str(obj)
            obj.delete()
            auditar(request, "ELIMINAR", entidad=m.titulo, nombre=nombre)
            messages.success(request, f"Registro «{nombre}» eliminado.")
        except ProtectedError:
            messages.error(request, f"No se puede eliminar «{obj}» porque tiene registros asociados. Desactívelo en su lugar.")
        return redirect("core:mantenedor", slug=slug)
    return render(request, "core/confirmar_eliminar.html", {"m": m, "obj": obj})


# ---------------------------------------------------------------- Auditoría
@requiere_rol("COORDINADOR")
def auditoria(request):
    qs = RegistroAuditoria.objects.select_related("usuario")
    for campo in ("accion", "entidad"):
        if request.GET.get(campo):
            qs = qs.filter(**{f"{campo}__icontains": request.GET[campo]})
    if request.GET.get("usuario"):
        qs = qs.filter(usuario__username__icontains=request.GET["usuario"])
    pagina = Paginator(qs, 50).get_page(request.GET.get("page"))
    return render(request, "core/auditoria.html", {"pagina": pagina})


# ---------------------------------------------------------------- Errores
def error_403(request, exception=None):
    return render(request, "errores/403.html", {"mensaje": str(exception or "")}, status=403)


def error_404(request, exception=None):
    return render(request, "errores/404.html", status=404)
