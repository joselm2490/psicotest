import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class PatientProfile(models.Model):
    """Clinical demographic profile for a registered patient/user."""

    class Gender(models.TextChoices):
        FEMALE = 'F', 'Femenino'
        MALE = 'M', 'Masculino'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='patient_profile',
    )
    age = models.PositiveSmallIntegerField()
    birth_date = models.DateField(null=True, blank=True)
    nationality = models.CharField(max_length=60, blank=True, default='')
    cedula = models.CharField(max_length=30, unique=True, null=True, blank=True, db_index=True)
    gender = models.CharField(max_length=20, choices=Gender.choices)
    phone_number = models.CharField(max_length=20, blank=True, default='')
    landline = models.CharField(max_length=20, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.user.get_full_name().upper()} ({self.cedula})'


class EnterpriseProfile(models.Model):
    """Commercial profile for an enterprise/corporate user (Jurídico or Firma Personal)."""

    class EntityType(models.TextChoices):
        JURIDICO = 'juridico', 'Jurídico'
        FIRMA_PERSONAL = 'firma_personal', 'Firma Personal'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='enterprise_profile',
    )
    entity_type = models.CharField(
        max_length=20,
        choices=EntityType.choices,
        default=EntityType.JURIDICO,
    )
    rif = models.CharField(max_length=30, unique=True, db_index=True)
    business_name = models.CharField(max_length=255)
    constitution_date = models.DateField(null=True, blank=True)
    legal_representative_name = models.CharField(max_length=255, blank=True, default='')
    legal_representative_id = models.CharField(max_length=20, blank=True, default='')
    legal_representative_phone = models.CharField(max_length=20, blank=True, default='')
    phone_number = models.CharField(max_length=20, blank=True, default='')
    landline = models.CharField(max_length=20, blank=True, default='')
    address = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.business_name} ({self.rif})'


class EmailVerificationCode(models.Model):
    """Single-use 6-digit email verification code sent during registration."""

    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=8)
    is_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def is_valid(self) -> bool:
        return not self.is_used and timezone.now() <= self.expires_at

    def __str__(self) -> str:
        return f'{self.email} · {self.code}'


class Assessment(models.Model):
    """Represents one of the psychological assessments available in the platform."""

    class Category(models.TextChoices):
        PERSONALITY = 'personality', 'Personalidad y Conducta'
        COGNITIVE = 'cognitive', 'Cognitivas y de Inteligencia'
        PROJECTIVE = 'projective', 'Pruebas Proyectivas'

    class TestType(models.TextChoices):
        IQ = 'iq', 'Test de Coeficiente Intelectual (CI)'
        BIG_FIVE = 'big_five', 'Test de Personalidad (Big Five)'
        RIASEC = 'riasec', 'Test de Orientación Profesional (RIASEC)'
        DISC = 'disc', 'Evaluación Conductual (DISC)'
        CLEAVER = 'cleaver', 'Perfil Laboral bajo Presión (Cleaver)'
        PF16 = 'pf16', '16 Factores de la Personalidad (16PF)'
        IPV = 'ipv', 'Inventario de Personalidad para Vendedores (IPV)'
        RAVEN = 'raven', 'Matrices Progresivas de Raven'
        DOMINO = 'domino', 'Test de Dominó (D-48 / D-70)'
        WONDERLIC = 'wonderlic', 'Test Rápido de Aptitud (Wonderlic)'
        TERMAN = 'terman', 'Test de Inteligencia (Terman-Merrill)'
        LUSCHER = 'luscher', 'Test de los Colores (Lüscher)'
        WARTEGG = 'wartegg', 'Test Proyectivo de Wartegg (8 Campos)'
        PROJECTIVE_DRAWING = 'projective_drawing', 'Prueba Proyectiva Gráfica'

    slug = models.SlugField(unique=True)
    title = models.CharField(max_length=150)
    subtitle = models.CharField(max_length=255)
    description = models.TextField()
    instructions = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.PERSONALITY,
    )
    test_type = models.CharField(max_length=25, choices=TestType.choices)
    estimated_minutes = models.PositiveSmallIntegerField(default=5)
    accent_color = models.CharField(max_length=30, default='indigo')
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self) -> str:
        return self.title


class Dimension(models.Model):
    """A measured trait, cognitive area, or vocational interest within an assessment."""

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='dimensions',
    )
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=120)
    short_label = models.CharField(max_length=40, blank=True)
    description = models.TextField()
    high_interpretation = models.TextField(blank=True)
    mid_interpretation = models.TextField(blank=True)
    low_interpretation = models.TextField(blank=True)
    recommended_careers = models.JSONField(default=list, blank=True)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']
        unique_together = ('assessment', 'code')

    def __str__(self) -> str:
        return f'{self.assessment.slug} · {self.name} ({self.code})'


class Question(models.Model):
    """An individual question or Likert statement belonging to an assessment."""

    class QuestionType(models.TextChoices):
        LIKERT = 'likert', 'Escala Likert (1-5)'
        TRICHOTOMOUS = 'trichotomous', 'Sí / Término medio / No'
        MULTIPLE_CHOICE = 'multiple_choice', 'Opción múltiple'
        FORCED_CHOICE = 'forced_choice', 'Elección forzada (Más / Menos)'
        LUSCHER_ROUND = 'luscher_round', 'Ordenamiento de Colores (Lüscher)'
        PROJECTIVE_CANVAS = 'projective_canvas', 'Dibujo Proyectivo + Asociación'

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    dimension = models.ForeignKey(
        Dimension,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    text = models.TextField()
    question_type = models.CharField(
        max_length=25,
        choices=QuestionType.choices,
        default=QuestionType.LIKERT,
    )
    is_reversed = models.BooleanField(
        default=False,
        help_text='Invierte la puntuación Likert (6 - valor) para ítems negativos.',
    )
    explanation = models.TextField(
        blank=True,
        help_text='Explicación mostrada en la revisión de resultados (útil para CI).',
    )
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self) -> str:
        return f'#{self.order} ({self.assessment.slug}): {self.text[:60]}'


class Choice(models.Model):
    """Answer option for multiple-choice questions (used in the IQ test)."""

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='choices',
    )
    label = models.CharField(max_length=8)
    text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self) -> str:
        return f'{self.label}) {self.text}'


class TestAttempt(models.Model):
    """A registered or guest user's completed or in-progress assessment attempt."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='attempts',
    )
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='attempts',
    )
    session_key = models.CharField(max_length=64, db_index=True)
    guest_name = models.CharField(max_length=80, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    summary_score = models.FloatField(null=True, blank=True)
    summary_code = models.CharField(max_length=64, blank=True)
    results_payload = models.JSONField(default=dict, blank=True)
    patient_snapshot = models.JSONField(default=dict, blank=True)
    result_email_sent_at = models.DateTimeField(null=True, blank=True)
    result_email_error = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-completed_at', '-started_at']

    def __str__(self) -> str:
        return f'{self.assessment.slug} · {self.id}'


class Answer(models.Model):
    """A single response within a TestAttempt."""

    attempt = models.ForeignKey(
        TestAttempt,
        on_delete=models.CASCADE,
        related_name='answers',
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answers',
    )
    likert_value = models.PositiveSmallIntegerField(null=True, blank=True)
    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    is_correct = models.BooleanField(null=True, blank=True)
    text_response = models.TextField(blank=True, default='')
    response_data = models.JSONField(default=dict, blank=True)

    class Meta:
        unique_together = ('attempt', 'question')

    def __str__(self) -> str:
        return f'{self.attempt_id} · Q{self.question_id}'


class AssessmentInvitation(models.Model):
    """Unique single-use test invitation sent by an enterprise to a candidate email."""

    TIME_LIMIT_CHOICES = [
        (10, '10 minutos'),
        (15, '15 minutos'),
        (20, '20 minutos'),
        (25, '25 minutos'),
        (30, '30 minutos'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enterprise = models.ForeignKey(
        EnterpriseProfile,
        on_delete=models.CASCADE,
        related_name='invitations',
    )
    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name='invitations',
    )
    invited_email = models.EmailField(db_index=True)
    time_limit_minutes = models.PositiveSmallIntegerField(
        choices=TIME_LIMIT_CHOICES,
        default=15,
    )
    candidate_first_name = models.CharField(max_length=150, blank=True, default='')
    candidate_last_name = models.CharField(max_length=150, blank=True, default='')
    candidate_nationality = models.CharField(
        max_length=2,
        choices=[('V', 'V - Venezolano'), ('E', 'E - Extranjero')],
        blank=True,
        default='',
    )
    candidate_cedula = models.CharField(max_length=30, blank=True, default='')
    candidate_birth_date = models.DateField(null=True, blank=True)
    candidate_age = models.PositiveSmallIntegerField(null=True, blank=True)
    candidate_gender = models.CharField(
        max_length=1,
        choices=PatientProfile.Gender.choices,
        blank=True,
        default='',
    )
    candidate_email = models.EmailField(blank=True, default='')
    attempt = models.OneToOneField(
        TestAttempt,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invitation',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.enterprise.business_name} · {self.invited_email} · {self.assessment.slug}'

    @property
    def candidate_full_name(self) -> str:
        return f'{self.candidate_first_name} {self.candidate_last_name}'.strip().upper()

    @property
    def formatted_cedula(self) -> str:
        raw = (self.candidate_cedula or '').strip().upper()
        if len(raw) > 1 and raw[0] in ('V', 'E') and raw[1:].isdigit():
            return f'{raw[0]}-{raw[1:]}'
        return raw

    @property
    def is_expired(self) -> bool:
        return bool(self.expires_at and timezone.now() > self.expires_at and self.completed_at is None)

    @property
    def status(self) -> str:
        if self.completed_at and self.attempt_id:
            return 'completado'
        if self.is_expired:
            return 'expirado'
        if self.started_at:
            return 'en_curso'
        return 'pendiente'
