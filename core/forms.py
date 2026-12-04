import secrets
import string

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm

from .models import Usuario
from .validadores import normalizar_rut, validar_rut


class FormularioBootstrapMixin:
    """Agrega clases de Bootstrap a todos los campos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            w = campo.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault("class", "form-check-input")
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs.setdefault("class", "form-select")
            else:
                w.attrs.setdefault("class", "form-control")


class LoginForm(FormularioBootstrapMixin, AuthenticationForm):
    username = forms.CharField(label="RUT", max_length=12, widget=forms.TextInput(attrs={"placeholder": "12345678-9", "autofocus": True}))

    error_messages = {
        "invalid_login": "RUT o contraseña incorrectos.",
        "inactive": "La cuenta está desactivada. Contacte al administrador.",
    }

    def clean_username(self):
        return normalizar_rut(self.cleaned_data["username"])


class CambioPasswordForm(FormularioBootstrapMixin, PasswordChangeForm):
    pass


def generar_password_temporal(largo: int = 12) -> str:
    """Contraseña temporal aleatoria que cumple las reglas de complejidad."""
    simbolos = "!#$%&*+-.?@"
    base = [secrets.choice(string.ascii_uppercase), secrets.choice(string.ascii_lowercase),
            secrets.choice(string.digits), secrets.choice(simbolos)]
    alfabeto = string.ascii_letters + string.digits + simbolos
    base += [secrets.choice(alfabeto) for _ in range(largo - len(base))]
    secrets.SystemRandom().shuffle(base)
    return "".join(base)


class UsuarioForm(FormularioBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ["username", "first_name", "last_name", "email", "telefono", "rol", "delegacion", "cargo", "is_active"]
        labels = {"first_name": "Nombres", "last_name": "Apellidos", "email": "Correo", "is_active": "Activo"}

    def __init__(self, *args, usuario_actual=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True
        self.fields["email"].required = True
        # Un coordinador no puede crear administradores (segregación de funciones)
        if usuario_actual is not None and not usuario_actual.es_admin:
            self.fields["rol"].choices = [c for c in Usuario.Rol.choices if c[0] != Usuario.Rol.ADMINISTRADOR]

    def clean_username(self):
        rut = normalizar_rut(self.cleaned_data["username"])
        validar_rut(rut)
        existe = Usuario.objects.filter(username=rut).exclude(pk=self.instance.pk).exists()
        if existe:
            raise forms.ValidationError("Ya existe un usuario con este RUT.")
        return rut

    def clean_email(self):
        correo = self.cleaned_data["email"].lower()
        if Usuario.objects.filter(email__iexact=correo).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un usuario con este correo.")
        return correo

    def clean(self):
        datos = super().clean()
        rol = datos.get("rol")
        if rol in (Usuario.Rol.DELEGADO, Usuario.Rol.FUNCIONARIO) and not datos.get("delegacion"):
            self.add_error("delegacion", "Los delegados y funcionarios deben pertenecer a una delegación.")
        if rol == Usuario.Rol.FUNCIONARIO and not datos.get("cargo"):
            self.add_error("cargo", "Indique el cargo del funcionario: define qué metas se le pueden asignar.")
        return datos
