import datetime
import re
import uuid

from django import forms
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from .models import Assessment, AssessmentInvitation, EnterpriseProfile, PatientProfile, TestAttempt

User = get_user_model()

INPUT_CSS = (
    'mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm '
    'text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:ring-2 '
    'focus:ring-teal-600/15 focus:outline-none transition'
)

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
NATURAL_CEDULA_REGEX = re.compile(r'^[VE]\d{1,8}$')
JURIDICO_RIF_REGEX = re.compile(r'^[JGC]\d{7,9}$')
FIRMA_PERSONAL_RIF_REGEX = re.compile(r'^[VE]\d{9}$')
MOBILE_PHONE_REGEX = re.compile(r'^(0412|0414|0416|0422|0424|0426)\d{7}$')
LANDLINE_PHONE_REGEX = re.compile(
    r'^02(?:12|3[4589]|4[0-9]|5[1-9]|6[1-9]|7[1-9]|8[1-9]|9[1-5])\d{7}$'
)


def _calculate_age(birth_date: datetime.date) -> int:
    """Return age in completed years for the given birth date."""
    today = datetime.date.today()
    return today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )


def _normalize_natural_cedula(raw_value: str) -> str:
    """Normalize a Venezuelan natural-person cedula to V/E + digits without hyphens."""
    cleaned = raw_value.strip().upper()
    if not cleaned:
        return ''
    first_char = cleaned[0]
    digits = re.sub(r'\D', '', cleaned)
    if first_char in 'VEJGC':
        return f'{first_char}{digits}'
    if digits:
        return f'V{digits}'
    return cleaned


def _validate_matching_passwords(
    form: forms.Form,
    cleaned_data: dict,
    field1: str = 'password',
    field2: str = 'password_confirm',
) -> None:
    """Ensure password and confirmation match when provided."""
    p1 = cleaned_data.get(field1)
    p2 = cleaned_data.get(field2)
    if (p1 or p2) and p1 != p2:
        form.add_error(field2, 'Las contraseñas no coinciden.')


def _build_unique_username(cedula: str) -> str:
    """Generate a unique internal Django username from the patient's cedula."""
    slug = re.sub(r'[^a-zA-Z0-9._-]', '', cedula.lower()) or uuid.uuid4().hex[:10]
    candidate = slug[:150]
    if not User.objects.filter(username=candidate).exists():
        return candidate
    return f'{slug[:135]}_{uuid.uuid4().hex[:8]}'[:150]


NATIONALITY_CHOICES = [
    ('V', 'V'),
    ('E', 'E'),
]

SELECT_PREFIX_CSS = (
    'w-20 shrink-0 rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm '
    'font-semibold text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/15 '
    'focus:outline-none transition'
)

INPUT_CEDULA_CSS = (
    'flex-1 min-w-0 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm '
    'text-slate-900 placeholder-slate-400 focus:border-teal-600 focus:ring-2 '
    'focus:ring-teal-600/15 focus:outline-none transition'
)


def _clean_cedula_digits(raw_value: str) -> str:
    """Validate and extract 6-10 numeric digits from a cedula input."""
    digits = re.sub(r'\D', '', (raw_value or '').strip())
    if not (6 <= len(digits) <= 10):
        raise forms.ValidationError('Ingrese un número de cédula válido (entre 6 y 10 dígitos).')
    return digits


class PatientRegistrationForm(forms.Form):
    """Registration form for personal (natural-person) patients."""

    nacionalidad = forms.ChoiceField(
        label='Nacionalidad',
        choices=NATIONALITY_CHOICES,
        initial='V',
        widget=forms.Select(attrs={'class': SELECT_PREFIX_CSS, 'aria-label': 'Nacionalidad'}),
    )
    cedula = forms.CharField(
        label='Cédula',
        max_length=10,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CEDULA_CSS,
                'inputmode': 'numeric',
                'pattern': '[0-9]*',
                'maxlength': '10',
                'placeholder': 'Ej. 12345678',
                'oninput': "this.value = this.value.replace(/\\D/g, '').slice(0, 10);",
            }
        ),
    )
    nombre = forms.CharField(
        label='Nombre',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. MARÍA'}),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. GONZÁLEZ'}),
    )
    fecha_nacimiento = forms.DateField(
        label='Fecha de nacimiento',
        widget=forms.DateInput(
            attrs={
                'type': 'date',
                'class': INPUT_CSS,
                'id': 'input-constitution-date',
                'min': '1920-01-01',
            }
        ),
    )
    genero = forms.ChoiceField(
        label='Género',
        choices=[('', 'Seleccione una opción...'), *PatientProfile.Gender.choices],
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-email',
                'placeholder': 'ejemplo@correo.com',
            }
        ),
    )
    password = forms.CharField(
        label='Contraseña',
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-password',
                'placeholder': 'Mínimo 8 caracteres',
            }
        ),
    )
    password_confirm = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-password-confirm',
                'placeholder': 'Repita su contraseña',
            }
        ),
    )

    def clean_nombre(self):
        return self.cleaned_data['nombre'].strip().upper()

    def clean_apellido(self):
        return self.cleaned_data['apellido'].strip().upper()

    def clean_fecha_nacimiento(self):
        birth_date = self.cleaned_data['fecha_nacimiento']
        min_date = datetime.date(1920, 1, 1)
        max_date = datetime.date.today()
        if birth_date < min_date:
            raise forms.ValidationError('La fecha no puede ser anterior al 01/01/1920.')
        if birth_date > max_date:
            raise forms.ValidationError('La fecha no puede ser posterior a la fecha actual.')
        return birth_date

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        if not EMAIL_REGEX.match(email):
            raise forms.ValidationError('Por favor, ingrese un correo electrónico válido.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe un paciente registrado con este correo electrónico.')
        return email

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        _validate_matching_passwords(self, cleaned_data)
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            full_cedula = f'{nat}{ced_digits}'
            if PatientProfile.objects.filter(cedula__iexact=full_cedula).exists():
                self.add_error('cedula', f'Ya existe un paciente registrado con la cédula {full_cedula}.')
            else:
                cleaned_data['cedula'] = full_cedula
        return cleaned_data

    def save(self, session_key: str | None = None):
        """Create the Django User, PatientProfile, and link any guest attempts in this session."""
        data = self.cleaned_data
        age = _calculate_age(data['fecha_nacimiento'])
        username_seed = data['correo'].split('@')[0]
        with transaction.atomic():
            user = User(
                username=_build_unique_username(username_seed),
                first_name=data['nombre'],
                last_name=data['apellido'],
                email=data['correo'],
            )
            user.set_password(data['password'])
            user.save()

            PatientProfile.objects.create(
                user=user,
                age=age,
                birth_date=data['fecha_nacimiento'],
                nationality=data['nacionalidad'],
                cedula=data['cedula'],
                gender=data['genero'],
            )

            if session_key:
                TestAttempt.objects.filter(
                    session_key=session_key,
                    user__isnull=True,
                ).update(user=user)

        return user


class EnterpriseRegistrationForm(forms.Form):
    """Commercial registration form for enterprise users (Jurídico / Firma Personal)."""

    entity_type = forms.ChoiceField(
        label='Tipo de Contribuyente / Empresa',
        choices=EnterpriseProfile.EntityType.choices,
        initial=EnterpriseProfile.EntityType.JURIDICO,
        widget=forms.RadioSelect,
    )
    rif = forms.CharField(
        label='RIF',
        max_length=30,
        widget=forms.HiddenInput(attrs={'id': 'id-enterprise-rif'}),
    )
    business_name = forms.CharField(
        label='Razón Social',
        max_length=255,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-business-name',
                'placeholder': 'Ej. Inversiones PsicoTest C.A.',
            }
        ),
    )
    correo = forms.EmailField(
        label='Correo electrónico corporativo',
        widget=forms.EmailInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-enterprise-email',
                'placeholder': 'contacto@empresa.com',
            }
        ),
    )
    phone_number = forms.CharField(
        label='Teléfono móvil',
        max_length=20,
        widget=forms.HiddenInput(attrs={'id': 'id-enterprise-phone-number'}),
    )
    landline = forms.CharField(
        label='Teléfono fijo',
        max_length=20,
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id-enterprise-landline'}),
    )
    address = forms.CharField(
        label='Dirección fiscal',
        required=False,
        widget=forms.Textarea(
            attrs={
                'class': INPUT_CSS,
                'rows': 2,
                'placeholder': 'Ej. Av. Principal, Edif. Centro Empresarial, Piso 3',
            }
        ),
    )
    password = forms.CharField(
        label='Contraseña',
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-enterprise-password',
                'placeholder': 'Mínimo 8 caracteres',
            }
        ),
    )
    password_confirm = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'id': 'input-enterprise-password-confirm',
                'placeholder': 'Repita su contraseña',
            }
        ),
    )

    def clean_business_name(self):
        return self.cleaned_data['business_name'].strip()

    def clean_address(self):
        return (self.cleaned_data.get('address') or '').strip()

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        if not EMAIL_REGEX.match(email):
            raise forms.ValidationError('Por favor, ingrese un correo electrónico válido.')
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta registrada con este correo electrónico.')
        return email

    def clean_rif(self):
        rif = _normalize_natural_cedula(self.cleaned_data['rif'])
        if not rif:
            raise forms.ValidationError('Debe ingresar un RIF válido.')
        if (
            EnterpriseProfile.objects.filter(rif__iexact=rif).exists()
            or PatientProfile.objects.filter(cedula__iexact=rif).exists()
        ):
            raise forms.ValidationError('Este RIF ya está registrado en el sistema.')
        derived_username = rif.lower()
        if User.objects.filter(username=derived_username).exists():
            raise forms.ValidationError(
                f"El nombre de usuario '{derived_username}' derivado de este RIF "
                'ya está registrado en el sistema.'
            )
        return rif

    def clean_phone_number(self):
        digits = re.sub(r'\D', '', self.cleaned_data.get('phone_number') or '')
        if not MOBILE_PHONE_REGEX.match(digits):
            raise forms.ValidationError(
                'Seleccione un código móvil válido (0412, 0414, 0416, 0422, 0424, 0426) '
                'y escriba exactamente 7 dígitos.'
            )
        return digits

    def clean_landline(self):
        raw = (self.cleaned_data.get('landline') or '').strip()
        if not raw:
            return ''
        digits = re.sub(r'\D', '', raw)
        if not LANDLINE_PHONE_REGEX.match(digits):
            raise forms.ValidationError(
                'Seleccione un código de área válido y escriba exactamente 7 dígitos para el teléfono fijo.'
            )
        return digits

    def clean(self):
        cleaned_data = super().clean()
        entity_type = cleaned_data.get('entity_type')
        rif = cleaned_data.get('rif')

        if rif:
            if entity_type == EnterpriseProfile.EntityType.JURIDICO:
                if not JURIDICO_RIF_REGEX.match(rif):
                    self.add_error(
                        'rif',
                        'El RIF para Persona Jurídica debe comenzar con J, G o C seguido de entre 7 y 9 dígitos numéricos.',
                    )
            elif entity_type == EnterpriseProfile.EntityType.FIRMA_PERSONAL:
                if not FIRMA_PERSONAL_RIF_REGEX.match(rif):
                    self.add_error(
                        'rif',
                        'El RIF para Firma Personal debe comenzar con V o E seguido de 9 dígitos numéricos.',
                    )

        _validate_matching_passwords(self, cleaned_data)
        return cleaned_data

    def save(self, session_key: str | None = None):
        """Create the Django User and EnterpriseProfile."""
        data = self.cleaned_data
        with transaction.atomic():
            user = User(
                username=_build_unique_username(data['rif']),
                first_name=data['business_name'][:150],
                email=data['correo'],
            )
            user.set_password(data['password'])
            user.save()

            EnterpriseProfile.objects.create(
                user=user,
                entity_type=data['entity_type'],
                rif=data['rif'],
                business_name=data['business_name'],
                phone_number=data['phone_number'],
                landline=data.get('landline', ''),
                address=data.get('address', ''),
            )

            if session_key:
                TestAttempt.objects.filter(
                    session_key=session_key,
                    user__isnull=True,
                ).update(user=user)

        return user


class PatientLoginForm(forms.Form):
    """Sign-in form using email and password only."""

    correo = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(
            attrs={
                'class': INPUT_CSS,
                'placeholder': 'ejemplo@correo.com',
            }
        ),
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'placeholder': '••••••••',
            }
        ),
    )

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get('correo') or '').strip().lower()
        password = cleaned.get('password') or ''
        if not email or not password:
            return cleaned

        user = (
            User.objects.select_related('patient_profile', 'enterprise_profile')
            .filter(email__iexact=email)
            .first()
        )
        if user is None or not user.is_active or not user.check_password(password):
            raise forms.ValidationError('Correo electrónico o contraseña incorrectos.')
        cleaned['user'] = user
        return cleaned


class _BaseAccountSettingsForm(forms.Form):
    """Shared email uniqueness & optional password change logic for settings forms."""

    correo = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={'class': INPUT_CSS, 'placeholder': 'ejemplo@correo.com'}),
    )
    new_password = forms.CharField(
        label='Nueva contraseña (opcional)',
        required=False,
        min_length=8,
        widget=forms.PasswordInput(
            attrs={'class': INPUT_CSS, 'placeholder': 'Dejar vacío para mantener la actual'}
        ),
    )
    new_password_confirm = forms.CharField(
        label='Confirmar nueva contraseña',
        required=False,
        widget=forms.PasswordInput(attrs={'class': INPUT_CSS, 'placeholder': 'Repita la nueva contraseña'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        if not EMAIL_REGEX.match(email):
            raise forms.ValidationError('Por favor, ingrese un correo electrónico válido.')
        qs = User.objects.filter(email__iexact=email)
        if self.user is not None:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError('Ya existe otra cuenta registrada con este correo electrónico.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        _validate_matching_passwords(
            self,
            cleaned_data,
            field1='new_password',
            field2='new_password_confirm',
        )
        return cleaned_data


class EnterpriseSendInvitationForm(forms.Form):
    """Enterprise form to select a test, duration (10-30 min), and recipient emails."""

    assessment = forms.ModelChoiceField(
        label='Evaluación psicométrica',
        queryset=Assessment.objects.filter(is_active=True).order_by('order', 'title'),
        empty_label='Seleccione una evaluación...',
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    time_limit_minutes = forms.TypedChoiceField(
        label='Tiempo límite de la evaluación',
        choices=AssessmentInvitation.TIME_LIMIT_CHOICES,
        coerce=int,
        initial=15,
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    emails_raw = forms.CharField(
        label='Correos destinatarios',
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_emails_raw'}),
    )

    def clean_emails_raw(self):
        raw = self.cleaned_data.get('emails_raw') or ''
        tokens = [t.strip().lower() for t in re.split(r'[\s,;]+', raw) if t.strip()]
        unique_emails = []
        seen = set()
        for email in tokens:
            if not EMAIL_REGEX.match(email):
                raise forms.ValidationError(f'El correo "{email}" no tiene un formato válido.')
            if email not in seen:
                seen.add(email)
                unique_emails.append(email)
        if not unique_emails:
            raise forms.ValidationError('Agrega al menos un correo electrónico a la lista antes de enviar.')
        return unique_emails


class CandidateInvitationForm(forms.Form):
    """Personal data form required before a candidate begins an invited test."""

    nacionalidad = forms.ChoiceField(
        label='Nacionalidad',
        choices=NATIONALITY_CHOICES,
        initial='V',
        widget=forms.Select(attrs={'class': SELECT_PREFIX_CSS, 'aria-label': 'Nacionalidad'}),
    )
    cedula = forms.CharField(
        label='Cédula',
        max_length=10,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CEDULA_CSS,
                'inputmode': 'numeric',
                'pattern': '[0-9]*',
                'maxlength': '10',
                'placeholder': 'Ej. 12345678',
                'oninput': "this.value = this.value.replace(/\\D/g, '').slice(0, 10);",
            }
        ),
    )
    nombre = forms.CharField(
        label='Nombre',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. MARÍA'}),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. GONZÁLEZ'}),
    )
    fecha_nacimiento = forms.DateField(
        label='Fecha de nacimiento',
        widget=forms.DateInput(
            attrs={
                'type': 'date',
                'class': INPUT_CSS,
                'min': '1920-01-01',
            }
        ),
    )
    genero = forms.ChoiceField(
        label='Género',
        choices=[('', 'Seleccione una opción...'), *PatientProfile.Gender.choices],
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        disabled=True,
        required=False,
        widget=forms.EmailInput(
            attrs={
                'class': INPUT_CSS + ' bg-slate-100 text-slate-500 cursor-not-allowed',
                'placeholder': 'ejemplo@correo.com',
                'readonly': 'readonly',
            }
        ),
    )

    def clean_nombre(self):
        return self.cleaned_data['nombre'].strip().upper()

    def clean_apellido(self):
        return self.cleaned_data['apellido'].strip().upper()

    def clean_fecha_nacimiento(self):
        birth_date = self.cleaned_data['fecha_nacimiento']
        min_date = datetime.date(1920, 1, 1)
        max_date = datetime.date.today()
        if birth_date < min_date:
            raise forms.ValidationError('La fecha no puede ser anterior al 01/01/1920.')
        if birth_date > max_date:
            raise forms.ValidationError('La fecha no puede ser posterior a la fecha actual.')
        return birth_date

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        if not EMAIL_REGEX.match(email):
            raise forms.ValidationError('Por favor, ingrese un correo electrónico válido.')
        return email


class PersonalSettingsForm(_BaseAccountSettingsForm):
    """Edit Personal (natural-person) user data."""

    nacionalidad = forms.ChoiceField(
        label='Nacionalidad',
        choices=NATIONALITY_CHOICES,
        initial='V',
        widget=forms.Select(attrs={'class': SELECT_PREFIX_CSS, 'aria-label': 'Nacionalidad'}),
    )
    cedula = forms.CharField(
        label='Cédula',
        max_length=10,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CEDULA_CSS,
                'inputmode': 'numeric',
                'pattern': '[0-9]*',
                'maxlength': '10',
                'placeholder': 'Ej. 12345678',
                'oninput': "this.value = this.value.replace(/\\D/g, '').slice(0, 10);",
            }
        ),
    )
    nombre = forms.CharField(
        label='Nombre',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase'}),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase'}),
    )
    fecha_nacimiento = forms.DateField(
        label='Fecha de nacimiento',
        widget=forms.DateInput(attrs={'type': 'date', 'class': INPUT_CSS, 'min': '1920-01-01'}),
    )
    genero = forms.ChoiceField(
        label='Género',
        choices=PatientProfile.Gender.choices,
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean_nombre(self):
        return self.cleaned_data['nombre'].strip().upper()

    def clean_apellido(self):
        return self.cleaned_data['apellido'].strip().upper()

    def clean_fecha_nacimiento(self):
        birth_date = self.cleaned_data['fecha_nacimiento']
        if birth_date < datetime.date(1920, 1, 1):
            raise forms.ValidationError('La fecha no puede ser anterior al 01/01/1920.')
        if birth_date > datetime.date.today():
            raise forms.ValidationError('La fecha no puede ser posterior a la fecha actual.')
        return birth_date

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            full_cedula = f'{nat}{ced_digits}'
            if (
                PatientProfile.objects.filter(cedula__iexact=full_cedula)
                .exclude(user=self.user)
                .exists()
            ):
                self.add_error('cedula', f'Ya existe otro usuario registrado con la cédula {full_cedula}.')
            else:
                cleaned_data['cedula'] = full_cedula
        return cleaned_data

    def save(self):
        data = self.cleaned_data
        with transaction.atomic():
            self.user.first_name = data['nombre']
            self.user.last_name = data['apellido']
            self.user.email = data['correo']
            if data.get('new_password'):
                self.user.set_password(data['new_password'])
            self.user.save()

            profile = self.user.patient_profile
            profile.nationality = data['nacionalidad']
            profile.cedula = data['cedula']
            profile.birth_date = data['fecha_nacimiento']
            profile.age = _calculate_age(data['fecha_nacimiento'])
            profile.gender = data['genero']
            profile.save()
        return self.user


class EnterpriseSettingsForm(_BaseAccountSettingsForm):
    """Edit Enterprise user commercial data."""

    business_name = forms.CharField(
        label='Razón Social / Nombre de la Firma',
        max_length=255,
        widget=forms.TextInput(attrs={'class': INPUT_CSS}),
    )
    phone_number = forms.CharField(
        label='Teléfono móvil',
        max_length=20,
        widget=forms.HiddenInput(attrs={'id': 'id-settings-phone-number'}),
    )
    landline = forms.CharField(
        label='Teléfono fijo',
        max_length=20,
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id-settings-landline'}),
    )
    address = forms.CharField(
        label='Dirección fiscal',
        required=False,
        widget=forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 2}),
    )

    def clean_business_name(self):
        return self.cleaned_data['business_name'].strip()

    def clean_address(self):
        return (self.cleaned_data.get('address') or '').strip()

    def clean_phone_number(self):
        digits = re.sub(r'\D', '', self.cleaned_data.get('phone_number') or '')
        if not MOBILE_PHONE_REGEX.match(digits):
            raise forms.ValidationError(
                'Seleccione un código móvil válido (0412, 0414, 0416, 0422, 0424, 0426) '
                'y escriba exactamente 7 dígitos.'
            )
        return digits

    def clean_landline(self):
        raw = (self.cleaned_data.get('landline') or '').strip()
        if not raw:
            return ''
        digits = re.sub(r'\D', '', raw)
        if not LANDLINE_PHONE_REGEX.match(digits):
            raise forms.ValidationError(
                'Seleccione un código de área válido y escriba exactamente 7 dígitos para el teléfono fijo.'
            )
        return digits

    def save(self):
        data = self.cleaned_data
        with transaction.atomic():
            self.user.first_name = data['business_name'][:150]
            self.user.email = data['correo']
            if data.get('new_password'):
                self.user.set_password(data['new_password'])
            self.user.save()

            enterprise = self.user.enterprise_profile
            enterprise.business_name = data['business_name']
            enterprise.phone_number = data['phone_number']
            enterprise.landline = data.get('landline', '')
            enterprise.address = data.get('address', '')
            enterprise.save()
        return self.user


class SuperuserSettingsForm(_BaseAccountSettingsForm):
    """Edit basic account data for superusers/staff without a profile."""

    nombre = forms.CharField(
        label='Nombre',
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': INPUT_CSS}),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': INPUT_CSS}),
    )

    def save(self):
        data = self.cleaned_data
        self.user.first_name = (data.get('nombre') or '').strip().upper()
        self.user.last_name = (data.get('apellido') or '').strip().upper()
        self.user.email = data['correo']
        if data.get('new_password'):
            self.user.set_password(data['new_password'])
        self.user.save()
        return self.user


class PasswordResetRequestForm(forms.Form):
    """Step 1 of account recovery: request a 6-digit verification code by email."""

    correo = forms.EmailField(
        label='Correo electrónico registrado',
        widget=forms.EmailInput(attrs={'class': INPUT_CSS, 'placeholder': 'ejemplo@correo.com'}),
    )

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is None:
            raise forms.ValidationError(
                'No encontramos una cuenta activa registrada con ese correo electrónico.'
            )
        self.cleaned_data['user'] = user
        return email


class PasswordResetCodeForm(forms.Form):
    """Step 2 of account recovery: verify the 6-digit code sent by email."""

    codigo = forms.CharField(
        label='Código de verificación',
        max_length=6,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CSS + ' text-center font-mono text-xl tracking-[0.3em]',
                'placeholder': '000000',
                'inputmode': 'numeric',
                'maxlength': '6',
            }
        ),
    )


class PasswordResetConfirmForm(forms.Form):
    """Step 3 of account recovery: set and confirm the new password."""

    new_password = forms.CharField(
        label='Nueva contraseña',
        min_length=8,
        widget=forms.PasswordInput(attrs={'class': INPUT_CSS, 'placeholder': 'Mínimo 8 caracteres'}),
    )
    new_password_confirm = forms.CharField(
        label='Confirmar nueva contraseña',
        widget=forms.PasswordInput(attrs={'class': INPUT_CSS, 'placeholder': 'Repita la contraseña'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        _validate_matching_passwords(
            self,
            cleaned_data,
            field1='new_password',
            field2='new_password_confirm',
        )
        return cleaned_data


class EnterpriseSendInvitationForm(forms.Form):
    """Enterprise form to select a test, duration (10-30 min), and recipient emails."""

    assessment = forms.ModelChoiceField(
        label='Evaluación psicométrica',
        queryset=Assessment.objects.filter(is_active=True).order_by('order', 'title'),
        empty_label='Seleccione una evaluación...',
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    time_limit_minutes = forms.TypedChoiceField(
        label='Tiempo límite de la evaluación',
        choices=AssessmentInvitation.TIME_LIMIT_CHOICES,
        coerce=int,
        initial=15,
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    emails_raw = forms.CharField(
        label='Correos destinatarios',
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_emails_raw'}),
    )

    def clean_emails_raw(self):
        raw = self.cleaned_data.get('emails_raw') or ''
        tokens = [t.strip().lower() for t in re.split(r'[\s,;]+', raw) if t.strip()]
        unique_emails = []
        seen = set()
        for email in tokens:
            if not EMAIL_REGEX.match(email):
                raise forms.ValidationError(f'El correo "{email}" no tiene un formato válido.')
            if email not in seen:
                seen.add(email)
                unique_emails.append(email)
        if not unique_emails:
            raise forms.ValidationError('Agrega al menos un correo electrónico a la lista antes de enviar.')
        return unique_emails


class CandidateInvitationForm(forms.Form):
    """Personal data form required before a candidate begins an invited test."""

    nacionalidad = forms.ChoiceField(
        label='Nacionalidad',
        choices=NATIONALITY_CHOICES,
        initial='V',
        widget=forms.Select(attrs={'class': SELECT_PREFIX_CSS, 'aria-label': 'Nacionalidad'}),
    )
    cedula = forms.CharField(
        label='Cédula',
        max_length=10,
        widget=forms.TextInput(
            attrs={
                'class': INPUT_CEDULA_CSS,
                'inputmode': 'numeric',
                'pattern': '[0-9]*',
                'maxlength': '10',
                'placeholder': 'Ej. 12345678',
                'oninput': "this.value = this.value.replace(/\\D/g, '').slice(0, 10);",
            }
        ),
    )
    nombre = forms.CharField(
        label='Nombre',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. MARÍA'}),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS + ' uppercase', 'placeholder': 'Ej. GONZÁLEZ'}),
    )
    fecha_nacimiento = forms.DateField(
        label='Fecha de nacimiento',
        widget=forms.DateInput(
            attrs={
                'type': 'date',
                'class': INPUT_CSS,
                'min': '1920-01-01',
            }
        ),
    )
    genero = forms.ChoiceField(
        label='Género',
        choices=[('', 'Seleccione una opción...'), *PatientProfile.Gender.choices],
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        disabled=True,
        required=False,
        widget=forms.EmailInput(
            attrs={
                'class': INPUT_CSS + ' bg-slate-100 text-slate-500 cursor-not-allowed',
                'placeholder': 'ejemplo@correo.com',
                'readonly': 'readonly',
            }
        ),
    )

    def clean_nombre(self):
        return self.cleaned_data['nombre'].strip().upper()

    def clean_apellido(self):
        return self.cleaned_data['apellido'].strip().upper()

    def clean_fecha_nacimiento(self):
        birth_date = self.cleaned_data['fecha_nacimiento']
        min_date = datetime.date(1920, 1, 1)
        max_date = datetime.date.today()
        if birth_date < min_date:
            raise forms.ValidationError('La fecha no puede ser anterior al 01/01/1920.')
        if birth_date > max_date:
            raise forms.ValidationError('La fecha no puede ser posterior a la fecha actual.')
        return birth_date

    def clean_cedula(self):
        return _clean_cedula_digits(self.cleaned_data.get('cedula', ''))

    def clean(self):
        cleaned_data = super().clean()
        nat = cleaned_data.get('nacionalidad')
        ced_digits = cleaned_data.get('cedula')
        if nat and ced_digits:
            cleaned_data['cedula'] = f'{nat}{ced_digits}'
        return cleaned_data

    def clean_correo(self):
        email = self.cleaned_data['correo'].strip().lower()
        if not EMAIL_REGEX.match(email):
            raise forms.ValidationError('Por favor, ingrese un correo electrónico válido.')
        return email
