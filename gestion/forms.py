from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.forms import FormularioBootstrapMixin
from core.models import Organizacion, Territorio, Usuario
from core.validadores import normalizar_rut, rut_valido
from metas.models import AsignacionMeta, ItemMeta, Periodo

from . import reglas
from .models import Actividad, Compromiso, EstadoValidacion, Evidencia, SubtipoAtencion
from .validadores import validar_archivo_evidencia

FECHA = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


def items_del_funcionario(funcionario, fecha=None):
    """Ítems con meta asignada en el período vigente; si no hay, los ítems del cargo."""
    periodo = Periodo.vigente(fecha or timezone.localdate())
    ids = []
    if periodo:
        ids = list(AsignacionMeta.objects.filter(periodo=periodo, funcionario=funcionario).values_list("item_id", flat=True))
    if ids:
        return ItemMeta.objects.filter(pk__in=ids)
    if funcionario.cargo_id:
        return ItemMeta.objects.filter(cargos=funcionario.cargo_id, activo=True)
    return ItemMeta.objects.filter(activo=True)


class ActividadForm(FormularioBootstrapMixin, forms.ModelForm):
    evidencia = forms.FileField(required=False, label="Evidencia (foto o PDF)", validators=[validar_archivo_evidencia],
                                widget=forms.ClearableFileInput(attrs={"accept": "image/*,.pdf", "capture": "environment"}))
    ingresa_tubo = forms.BooleanField(required=False, label="Ingresar al Tubo como compromiso futuro")
    fecha_compromiso = forms.DateField(required=False, label="Fecha comprometida (si ingresa al Tubo)", widget=FECHA)

    class Meta:
        model = Actividad
        fields = ["fecha", "item", "descripcion", "accion", "naturaleza", "contacto_nombre", "contacto_telefono",
                  "usuario_es_delegado", "subtipo", "organizacion"]
        widgets = {"fecha": FECHA}
        labels = {"item": "Ítem de meta", "subtipo": "Tipo de atención", "organizacion": "Organización comunitaria"}

    def __init__(self, *args, funcionario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.funcionario = funcionario
        if not self.instance.pk:
            self.fields["fecha"].initial = timezone.localdate()
        self.fields["item"].queryset = items_del_funcionario(funcionario)
        self.fields["subtipo"].queryset = SubtipoAtencion.objects.filter(activo=True).select_related("tipo")
        self.fields["subtipo"].required = False
        self.fields["organizacion"].queryset = Organizacion.objects.filter(territorio__delegacion=funcionario.delegacion_id)
        self.fields["organizacion"].required = False
        if self.instance.pk:
            for campo in ("ingresa_tubo", "fecha_compromiso"):
                self.fields.pop(campo)

    def clean(self):
        datos = super().clean()
        fecha = datos.get("fecha")
        # Las reglas de fecha se aplican al ingreso; corregir un registro observado sin cambiar su fecha está permitido.
        if fecha and (not self.instance.pk or fecha != self.instance.fecha):
            reglas.validar_fecha_actividad(fecha, timezone.localdate())
            reglas.validar_limite_diario(self.funcionario, fecha, excluir_pk=self.instance.pk)
        if datos.get("ingresa_tubo"):
            fc = datos.get("fecha_compromiso")
            if not fc:
                self.add_error("fecha_compromiso", "Indique la fecha comprometida para ingresar al Tubo.")
            elif fc < timezone.localdate():
                self.add_error("fecha_compromiso", "La fecha comprometida no puede estar en el pasado.")
            if not datos.get("contacto_nombre"):
                self.add_error("contacto_nombre", "El Tubo requiere el nombre del solicitante.")
        return datos


class CompromisoForm(FormularioBootstrapMixin, forms.ModelForm):
    version = forms.IntegerField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Compromiso
        fields = ["descripcion", "origen", "solicitante_nombre", "solicitante_rut", "solicitante_telefono", "territorio",
                  "responsable", "fecha_compromiso", "area_apoyo", "item", "observaciones"]
        widgets = {"fecha_compromiso": FECHA, "observaciones": forms.Textarea(attrs={"rows": 3})}
        labels = {"item": "Ítem de meta al que suma (opcional)", "origen": "Origen", "territorio": "Territorio"}

    def __init__(self, *args, delegacion=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["territorio"].queryset = Territorio.objects.filter(delegacion=delegacion, activo=True)
        self.fields["responsable"].queryset = Usuario.objects.filter(delegacion=delegacion, is_active=True)
        self.fields["item"].queryset = ItemMeta.objects.filter(activo=True)
        self.fields["item"].required = False
        if self.instance.pk:
            self.fields["version"].initial = self.instance.version

    def clean_solicitante_rut(self):
        rut = self.cleaned_data.get("solicitante_rut", "")
        if rut:
            if not rut_valido(rut):
                raise ValidationError("El RUT del solicitante no es válido.")
            rut = normalizar_rut(rut)
        return rut

    def clean_fecha_compromiso(self):
        fecha = self.cleaned_data["fecha_compromiso"]
        if not self.instance.pk and fecha < timezone.localdate():
            raise ValidationError("La fecha comprometida no puede estar en el pasado.")
        return fecha

    def clean(self):
        datos = super().clean()
        if self.instance.pk and datos.get("version") not in (None, self.instance.version):
            raise ValidationError("Otro usuario modificó este compromiso mientras usted lo editaba. "
                                  "Recargue la página para ver la versión actual antes de guardar.")
        return datos


class CambioEstadoForm(FormularioBootstrapMixin, forms.Form):
    estado = forms.ChoiceField(choices=Compromiso.Estado.choices)
    observacion = forms.CharField(max_length=250, required=False, label="Observación del avance",
                                  widget=forms.TextInput(attrs={"placeholder": "Qué se hizo o por qué cambia la fecha"}))
    version = forms.IntegerField(widget=forms.HiddenInput)


class ValidacionForm(FormularioBootstrapMixin, forms.Form):
    estado = forms.ChoiceField(choices=[c for c in EstadoValidacion.choices if c[0] != EstadoValidacion.PENDIENTE],
                               label="Decisión")
    observacion = forms.CharField(max_length=250, required=False, label="Observación")

    def clean(self):
        datos = super().clean()
        if datos.get("estado") != EstadoValidacion.APROBADA and not datos.get("observacion", "").strip():
            self.add_error("observacion", "Indique el motivo del rechazo o los antecedentes que faltan.")
        return datos


class EvidenciaForm(FormularioBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Evidencia
        fields = ["archivo", "descripcion"]
        widgets = {"archivo": forms.ClearableFileInput(attrs={"accept": "image/*,.pdf", "capture": "environment"})}
