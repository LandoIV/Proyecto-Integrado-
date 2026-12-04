from django import forms

from core.forms import FormularioBootstrapMixin
from core.models import Usuario

from .models import Ajuste, Ausencia

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AusenciaForm(FormularioBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Ausencia
        fields = ["funcionario", "tipo", "desde", "hasta", "observacion"]
        widgets = {"desde": FECHA, "hasta": FECHA}

    def __init__(self, *args, funcionarios=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["funcionario"].queryset = funcionarios if funcionarios is not None else Usuario.objects.none()


class AjusteForm(FormularioBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Ajuste
        fields = ["funcionario", "periodo", "tipo", "fecha", "descripcion", "medio", "respaldo"]
        widgets = {"fecha": FECHA}
        labels = {"respaldo": "Respaldo formal (correo, foto del libro, carta)"}

    def __init__(self, *args, funcionarios=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["funcionario"].queryset = funcionarios if funcionarios is not None else Usuario.objects.none()

    def clean(self):
        datos = super().clean()
        periodo, fecha = datos.get("periodo"), datos.get("fecha")
        if periodo and fecha and not (periodo.fecha_inicio <= fecha <= periodo.fecha_fin):
            self.add_error("fecha", "La fecha debe estar dentro del período seleccionado.")
        if periodo and periodo.cerrado:
            self.add_error("periodo", "El período está cerrado.")
        return datos
