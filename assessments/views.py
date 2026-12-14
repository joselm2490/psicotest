from datetime import date, timedelta
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import (
    CandidateInvitationForm,
    EnterpriseRegistrationForm,
    EnterpriseSendInvitationForm,
    EnterpriseSettingsForm,
    PasswordResetCodeForm,
    PasswordResetConfirmForm,
    PasswordResetRequestForm,
    PatientLoginForm,
    PatientRegistrationForm,
    PersonalSettingsForm,
    SuperuserSettingsForm,
    _calculate_age,
)
from .models import (
    Answer,
    Assessment,
    AssessmentInvitation,
    Choice,
    EmailVerificationCode,
    EnterpriseProfile,
    PatientProfile,
    TestAttempt,
)
from .pdf_utils import build_attempt_pdf
from .services import score_attempt

User = get_user_model()


def _ensure_session_key(request) -> str:
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def home(request):
    if request.user.is_authenticated and request.user.is_superuser:
        return redirect('assessments:superuser_dashboard')
    if request.user.is_authenticated and getattr(request.user, 'enterprise_profile', None) is not None:
        return redirect('assessments:enterprise_dashboard')

    assessments = (
        Assessment.objects.filter(is_active=True, category=Assessment.Category.PERSONALITY)
        .annotate(question_count=Count('questions'))
        .order_by('order', 'id')
    )
    recent_attempts = []
    if request.user.is_authenticated:
        query = Q(user=request.user)
        if request.session.session_key:
            query |= Q(session_key=request.session.session_key, user__isnull=True)
        recent_attempts = list(
            TestAttempt.objects.filter(query, completed_at__isnull=False)
            .select_related('assessment')
            .order_by('-completed_at')[:6]
        )

    return render(
        request,
        'assessments/home.html',
        {
            'assessments': assessments,
            'recent_attempts': recent_attempts,
        },
    )


SCIENTIFIC_REFERENCES = [
    {
        'slug': 'otis',
        'title': 'Test de Inteligencia General · Otis Sencillo (Forma A)',
        'category': 'Cognitivo y Factor G',
        'authors': 'Arthur S. Otis (1922) · Adaptación española: Hogrefe TEA Ediciones · Cuadernillo UNAM (Pérez Vite)',
        'basis': (
            'Filtro rápido (screening) de inteligencia general, comprensión de instrucciones y lógica cotidiana '
            'en 4 áreas ómnibus: aritmética comercial, silogismos categóricos, analogías verbales y organización/codificación.'
        ),
        'citations': [
            {
                'label': 'Cuadernillo de Prácticas 1: Pruebas de Inteligencia OTIS (UNAM)',
                'source': 'Facultad de Psicología UNAM (PDF)',
                'url': 'https://www.psicologia.unam.mx/documentos/pdf/publicaciones/Cuadernillo_de_practicas_1._Pruebas_de_Inteligencia_OTIS_Gerardo_Perez_Vite_San_Pedro_TAD_6_y_7_sem_.pdf',
            },
            {
                'label': 'Ficha Técnica OTIS Sencillo (Test de Inteligencia General)',
                'source': 'Hogrefe TEA Ediciones',
                'url': 'https://www.hogrefe-tea.com/public/catalogo/producto/OTIS-SENCILLO--TEST-DE-INTELIGENCIA-GENERAL',
            },
        ],
    },
    {
        'slug': 'personalidad',
        'title': 'Marcadores Big Five de Goldberg (IPIP-50)',
        'category': 'Personalidad y Conducta',
        'authors': 'Lewis R. Goldberg (1992/2006) · International Personality Item Pool (Oregon Research Institute)',
        'basis': (
            '50 reactivos públicos con clave oficial directa (+) e inversa (-) para evaluar los 5 rasgos estables '
            'de personalidad: Extraversión (E), Amabilidad (A), Responsabilidad (C), Estabilidad Emocional (N) e Intelecto/Apertura (O).'
        ),
        'citations': [
            {
                'label': 'Repositorio Oficial IPIP: 50-Item Big-Five Factor Markers (Ítems y Clave)',
                'source': 'Oregon Research Institute (IPIP)',
                'url': 'https://ipip.ori.org/new_ipip-50-item-scale.htm',
            },
            {
                'label': 'Validación hispanohablante del IPIP-50',
                'source': 'The Spanish Journal of Psychology (2020)',
                'url': 'https://www.researchgate.net/publication/342306844_An_Examination_of_the_Spanish_Translation_of_the_50-item_International_Personality_Item_Pool_Big-five_Inventory_in_a_Spanish_Speaking_Peruvian_Sample',
            },
        ],
    },
    {
        'slug': 'orientacion-profesional',
        'title': 'Explorador de Intereses Vocacionales (O*NET Interest Profiler · RIASEC)',
        'category': 'Orientación Vocacional',
        'authors': 'John L. Holland (1985/1997) · Rounds, Su, Lewis & Rivkin (O*NET Interest Profiler, 2010)',
        'basis': (
            '36 reactivos oficiales en español de O*NET / Mi Próximo Paso (U.S. Department of Labor, CC BY 4.0) '
            'para medir ajuste motivacional persona-puesto (RIASEC) y generar el código Holland de 3 letras.'
        ),
        'citations': [
            {
                'label': 'O*NET Resource Center · Interest Profiler (Documentación Psicométrica y Claves)',
                'source': 'U.S. Department of Labor · O*NET',
                'url': 'https://www.onetcenter.org/IP.html',
            },
            {
                'label': 'Versión Oficial en Español (Mi Próximo Paso)',
                'source': 'O*NET Interest Profiler',
                'url': 'https://onetinterestprofiler.org/es/',
            },
        ],
    },
    {
        'slug': 'disc',
        'title': 'Evaluación Conductual DISC (Modelo de Marston)',
        'category': 'Personalidad y Conducta',
        'authors': 'William Moulton Marston (1928) · Walter V. Clarke (1956)',
        'basis': (
            'Evaluación ipsativa en 24 bloques de elección forzada (+1 / -1) para medir estilo de comunicación, '
            'liderazgo, trabajo en equipo y adaptación al ritmo del entorno laboral (D, I, S, C).'
        ),
        'citations': [
            {
                'label': 'Estudio psicométrico sobre instrumentos ipsativos DISC en selección laboral',
                'source': 'Dialnet / UAM (PDF)',
                'url': 'https://dialnet.unirioja.es/descarga/articulo/8713145.pdf',
            },
        ],
    },
    {
        'slug': 'cleaver',
        'title': 'Técnica Cleaver (Comportamiento Laboral · Autodescripción)',
        'category': 'Personalidad y Conducta',
        'authors': 'John P. Cleaver (Cleaver System, 1959)',
        'basis': (
            '24 tétradas oficiales (+ / -) para contrastar Comportamiento Natural (T = M - L), Motivación (M) y '
            'Reacción bajo Presión (L), incluyendo validez del protocolo, máscaras adaptativas y 12 combinaciones.'
        ),
        'citations': [
            {
                'label': 'Documentación técnica de la Técnica Cleaver, tétradas y claves factoriales',
                'source': 'Hirint · Guía Técnica Cleaver',
                'url': 'https://hirint.io/test-cleaver/',
            },
        ],
    },
    {
        'slug': '16pf',
        'title': 'Cuestionario Factorial de Personalidad 16PF-5 (Forma Abreviada)',
        'category': 'Personalidad y Conducta',
        'authors': 'R. B. Cattell, A. K. S. Cattell y H. E. P. Cattell (1993) · Adaptación: Nicolás Seisdedos (TEA Ediciones)',
        'basis': (
            '16 escalas primarias bipolares (con Factor B objetivo de rendimiento cognitivo), 5 dimensiones globales '
            '(Ext, Ans, Dur, Ind, AuC) y 3 estilos de respuesta (MI, IN, AQ) en decatipos (media = 5,5; DT = 2,0).'
        ),
        'citations': [
            {
                'label': 'Evaluación técnica oficial del 16PF-5 (COP España)',
                'source': 'Consejo General de la Psicología de España (PDF)',
                'url': 'https://www.cop.es/uploads/pdf/16pf5.pdf',
            },
            {
                'label': 'Ficha técnica y baremación en decatipos del 16PF-5',
                'source': 'Universidad Autónoma de Madrid (UAM · PDF)',
                'url': 'https://www.uam.es/uam/media/doc/1606882369016/16pf-5.pdf',
            },
        ],
    },
    {
        'slug': 'ipv',
        'title': 'IPV · Inventario de Personalidad para Vendedores',
        'category': 'Personalidad y Conducta',
        'authors': 'Les Editions du Centre de Psychologie Appliquée (ECPA, 1977) · Adaptación Hogrefe TEA Ediciones',
        'basis': (
            'Diagnóstico de Disposición General para la Venta (DGV), Receptividad (R: escalas I–IV), Agresividad '
            'Comercial (A: escalas V–VIII) y 9 rasgos en decatipos (media = 5,5; D.E. = 2,0).'
        ),
        'citations': [
            {
                'label': 'Extracto oficial del Manual Técnico del IPV (9.ª edición)',
                'source': 'Hogrefe TEA Ediciones (PDF)',
                'url': 'https://www.hogrefe-tea.com/recursos/Ejemplos/IPV_extracto_web.pdf',
            },
            {
                'label': 'Ficha psicométrica IPV',
                'source': 'Gabinete Psicométrico · Universidad de Lima',
                'url': 'https://www.ulima.edu.pe/pregrado/psicologia/gabinete-psicometrico/ipv-inventario-de-personalidad-para-vendedores',
            },
        ],
    },
    {
        'slug': 'raven',
        'title': 'Test de Matrices Progresivas de Raven (Escala General · SPM)',
        'category': 'Cognitivo y Factor G',
        'authors': 'John C. Raven (1938/1996) · Teoría Bifactorial de Charles Spearman (Factor G)',
        'basis': (
            '20 matrices puramente figurales en las 5 Series progresivas (A–E) con proyección /60, percentiles, '
            'Rangos I–V y fórmula oficial de consistencia por discrepancia (D = PS - PE, tolerancia +/-2).'
        ),
        'citations': [
            {
                'label': 'Documentación técnica de calificación, discrepancia y baremos Raven SPM',
                'source': 'StimulusPro · Guía Técnica Raven',
                'url': 'https://stimuluspro.com/blog/test-de-raven/',
            },
            {
                'label': 'Cuadernillo y Baremo Oficial del Test de Matrices Progresivas de Raven',
                'source': 'Universidad Veracruzana (PDF)',
                'url': 'https://www.uv.mx/pozarica/trabajosocial/files/2024/08/Test-Raven-de-Matrices-Progresivas-cuadernillo-bis.pdf',
            },
        ],
    },
    {
        'slug': 'domino',
        'title': 'Test de Dominó (D-48 de Anstey / D-70)',
        'category': 'Cognitivo y Factor G',
        'authors': 'Edgar Anstey (D-48, 1944) · F. Kowrousky y P. Rennes (D-70, 1970)',
        'basis': (
            'Razonamiento lógico-sistemático y aritmética modular cíclica (0–6) en 3 leyes (Progresión, Simetría y '
            'Matrices), con proyección a escala /44, percentil (Pc) y Rango I–V sin penalización por error.'
        ),
        'citations': [
            {
                'label': 'El Test de Dominós: Elaboración de Baremos y Estandarización del D-48',
                'source': 'Dialnet / UNMSM (PDF)',
                'url': 'https://dialnet.unirioja.es/descarga/articulo/6123420.pdf',
            },
        ],
    },
    {
        'slug': 'wonderlic',
        'title': 'Prueba Wonderlic de Evaluación Rápida (Forma A)',
        'category': 'Cognitivo y Factor G',
        'authors': 'E. F. Wonderlic (1939/1981) · Adaptación UNAM',
        'basis': (
            'Agilidad mental y precisión bajo presión de tiempo (12 minutos exactos) con proyección a 50 reactivos, '
            'Tabla 2 oficial de ajuste por edad (+0 a +5 pts) y Tabla 3 normativa por puesto.'
        ),
        'citations': [
            {
                'label': 'Cuadernillo Oficial, Claves y Tablas Normativas Wonderlic Forma A',
                'source': 'SlideShare · Manual Wonderlic UNAM',
                'url': 'https://es.slideshare.net/slideshow/testwonderlicpdf/251978379',
            },
        ],
    },
    {
        'slug': 'terman-merrill',
        'title': 'Escala de Inteligencia Terman-Merrill (10 Series)',
        'category': 'Cognitivo y Factor G',
        'authors': 'Lewis M. Terman y Maud A. Merrill (1937/1960) · Editorial El Manual Moderno',
        'basis': (
            'Evaluación integral de CI y 10 aptitudes cognitivas específicas (Información a Anticipación) con '
            'proyección /207, capacidad de aprendizaje y gráfica de rendimiento en 7 niveles (M.B. a M.A.).'
        ),
        'citations': [
            {
                'label': 'Manual técnico y claves de calificación Terman-Merrill (10 Series)',
                'source': 'Psychaanalyse (PDF)',
                'url': 'https://www.psychaanalyse.com/pdf/test_terman_merril_espanol.pdf',
            },
            {
                'label': 'Cuadernillo oficial de aplicación Terman-Merrill',
                'source': 'Cuadernillo 10 Series (PDF)',
                'url': 'https://fidelmafca.weebly.com/uploads/4/0/4/7/4047781/__2.-_cuadernillo_de_aplicacin_terman_ingeligencia.pdf',
            },
        ],
    },
]


def system_purpose_view(request):
    """Display the practical purpose, target audiences, and scope of PsicoTest."""
    return render(request, 'assessments/system_purpose.html')


def scientific_info_view(request):
    """Display methodology, thesis compilation background, and bibliographic links for active personality tests."""
    active_slugs = set(
        Assessment.objects.filter(
            is_active=True,
            category=Assessment.Category.PERSONALITY,
        ).values_list('slug', flat=True)
    )
    references = [item for item in SCIENTIFIC_REFERENCES if item['slug'] in active_slugs]
    categories = []
    seen = set()
    for item in references:
        cat = item['category']
        if cat not in seen:
            seen.add(cat)
            categories.append(cat)

    return render(
        request,
        'assessments/scientific_info.html',
        {
            'references': references,
            'categories': categories,
        },
    )


def _build_personal_snapshot(user, profile, attempt) -> dict:
    completed_local = (
        timezone.localtime(attempt.completed_at).strftime('%d/%m/%Y %H:%M:%S')
        if attempt.completed_at
        else ''
    )
    return {
        'nombre': user.first_name.upper(),
        'apellido': user.last_name.upper(),
        'nombre_completo': (user.get_full_name() or user.username).upper(),
        'nacionalidad': profile.nationality or '',
        'cedula': profile.cedula or '',
        'correo': user.email,
        'fecha_nacimiento': profile.birth_date.strftime('%d/%m/%Y') if profile.birth_date else '',
        'edad': profile.age,
        'genero': profile.get_gender_display(),
        'test_slug': attempt.assessment.slug,
        'test_titulo': attempt.assessment.title,
        'test_tipo': attempt.assessment.get_test_type_display(),
        'fecha_hora_completado': completed_local,
    }


def _build_invitation_snapshot(invitation, attempt) -> dict:
    completed_local = (
        timezone.localtime(attempt.completed_at).strftime('%d/%m/%Y %H:%M:%S')
        if attempt.completed_at
        else ''
    )
    return {
        'nombre': invitation.candidate_first_name.upper(),
        'apellido': invitation.candidate_last_name.upper(),
        'nombre_completo': invitation.candidate_full_name,
        'nacionalidad': invitation.candidate_nationality or '',
        'cedula': invitation.candidate_cedula or '',
        'correo': invitation.candidate_email or invitation.invited_email,
        'fecha_nacimiento': (
            invitation.candidate_birth_date.strftime('%d/%m/%Y')
            if invitation.candidate_birth_date
            else ''
        ),
        'edad': invitation.candidate_age,
        'genero': invitation.get_candidate_gender_display(),
        'test_slug': attempt.assessment.slug,
        'test_titulo': attempt.assessment.title,
        'test_tipo': attempt.assessment.get_test_type_display(),
        'fecha_hora_completado': completed_local,
        'empresa_solicitante': invitation.enterprise.business_name,
    }


def _send_result_email_with_snapshot(request, attempt, recipient_email: str, snapshot: dict) -> None:
    """Persist snapshot in DB and email the result + PDF download link."""
    attempt.patient_snapshot = snapshot

    if not recipient_email:
        attempt.save(update_fields=['patient_snapshot'])
        return

    pdf_url = request.build_absolute_uri(reverse('assessments:attempt_pdf', args=[attempt.id]))
    report_url = request.build_absolute_uri(reverse('assessments:attempt_result', args=[attempt.id]))
    dimensions = (attempt.results_payload or {}).get('dimensions', [])

    html_message = render_to_string(
        'assessments/emails/test_result.html',
        {
            'attempt': attempt,
            'assessment': attempt.assessment,
            'snapshot': snapshot,
            'dimensions': dimensions,
            'pdf_url': pdf_url,
            'report_url': report_url,
        },
    )
    plain_message = strip_tags(html_message)

    try:
        send_mail(
            subject=f'Resultado de tu {attempt.assessment.title} · PsicoTest',
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            html_message=html_message,
            fail_silently=False,
        )
        attempt.result_email_sent_at = timezone.now()
        attempt.result_email_error = ''
    except Exception as exc:
        attempt.result_email_error = str(exc)[:500]

    attempt.save(update_fields=['patient_snapshot', 'result_email_sent_at', 'result_email_error'])


def _send_personal_result_email(request, attempt) -> None:
    """Persist personal snapshot in DB and email the result + PDF download link to Personal users."""
    user = attempt.user
    if not user or not user.email:
        return
    profile = getattr(user, 'patient_profile', None)
    if profile is None:
        return

    snapshot = _build_personal_snapshot(user, profile, attempt)
    _send_result_email_with_snapshot(request, attempt, user.email, snapshot)


def _build_assessment_render_context(assessment, questions, invitation=None):
    remaining_seconds = None
    form_action_url = reverse('assessments:take_assessment', args=[assessment.slug])
    forced_time_limit_minutes = None
    if invitation is not None:
        forced_time_limit_minutes = invitation.time_limit_minutes
        form_action_url = reverse('assessments:invitation_take', args=[invitation.id])
        if invitation.expires_at:
            remaining_seconds = max(0, int((invitation.expires_at - timezone.now()).total_seconds()))
        else:
            remaining_seconds = invitation.time_limit_minutes * 60

    return {
        'assessment': assessment,
        'questions': questions,
        'invitation': invitation,
        'forced_time_limit_minutes': forced_time_limit_minutes,
        'remaining_seconds': remaining_seconds,
        'form_action_url': form_action_url,
        'likert_options': [
            (1, 'Totalmente en desacuerdo'),
            (2, 'En desacuerdo'),
            (3, 'Neutral'),
            (4, 'De acuerdo'),
            (5, 'Totalmente de acuerdo'),
        ],
        'trichotomous_options': [
            (3, 'Sí'),
            (2, 'Término medio'),
            (1, 'No'),
        ],
        'luscher_colors': [
            ('1', 'Azul oscuro', '#1E3A8A', '#FFFFFF'),
            ('2', 'Verde', '#047857', '#FFFFFF'),
            ('3', 'Rojo', '#DC2626', '#FFFFFF'),
            ('4', 'Amarillo', '#FACC15', '#0F172A'),
            ('5', 'Violeta', '#7E22CE', '#FFFFFF'),
            ('6', 'Marrón', '#92400E', '#FFFFFF'),
            ('7', 'Gris', '#9CA3AF', '#0F172A'),
            ('8', 'Negro', '#111827', '#FFFFFF'),
        ],
    }


def _take_assessment_flow(request, assessment, invitation=None):
    questions = list(
        assessment.questions.select_related('dimension')
        .prefetch_related('choices')
        .order_by('order', 'id')
    )

    if request.method == 'POST':
        if invitation is not None:
            if invitation.completed_at and invitation.attempt_id:
                return redirect('assessments:attempt_result', attempt_id=invitation.attempt_id)
            if invitation.expires_at and timezone.now() > invitation.expires_at + timedelta(seconds=20):
                return render(
                    request,
                    'assessments/invitation_intro.html',
                    {'invitation': invitation, 'expired': True},
                )

        session_key = _ensure_session_key(request)
        if invitation is not None:
            guest_name = invitation.candidate_full_name[:80]
        else:
            guest_name = request.POST.get('guest_name', '').strip()[:80]
            if not guest_name and request.user.is_authenticated:
                guest_name = request.user.get_full_name().upper()[:80]

        try:
            duration_seconds = int(request.POST.get('duration_seconds', '0') or 0)
        except ValueError:
            duration_seconds = 0

        auto_submitted = invitation is not None and request.POST.get('auto_submitted') == '1'
        parsed_answers = []
        missing_questions = []

        for question in questions:
            qt = question.question_type
            if qt == question.QuestionType.MULTIPLE_CHOICE:
                raw_val = request.POST.get(f'question_{question.id}')
                if not raw_val:
                    missing_questions.append(question.order)
                    continue
                choice = get_object_or_404(Choice, id=raw_val, question=question)
                parsed_answers.append((question, None, choice, choice.is_correct, '', {}))

            elif qt == question.QuestionType.FORCED_CHOICE:
                most_val = (request.POST.get(f'question_{question.id}_most') or '').strip()
                least_val = (request.POST.get(f'question_{question.id}_least') or '').strip()
                if not most_val or not least_val or most_val == least_val:
                    missing_questions.append(question.order)
                    continue
                parsed_answers.append(
                    (question, None, None, None, '', {'most': most_val, 'least': least_val})
                )

            elif qt == question.QuestionType.LUSCHER_ROUND:
                raw_order = (request.POST.get(f'question_{question.id}_order') or '').strip()
                order_list = [c.strip() for c in raw_order.split(',') if c.strip()]
                if len(order_list) != 8 or set(order_list) != {'1', '2', '3', '4', '5', '6', '7', '8'}:
                    missing_questions.append(question.order)
                    continue
                parsed_answers.append((question, None, None, None, '', {'order': order_list}))

            elif qt == question.QuestionType.PROJECTIVE_CANVAS:
                title_val = (request.POST.get(f'question_{question.id}_title') or '').strip()[:200]
                image_val = (request.POST.get(f'question_{question.id}_image') or '').strip()
                if not title_val and not image_val:
                    missing_questions.append(question.order)
                    continue
                parsed_answers.append(
                    (question, None, None, None, title_val, {'image_data': image_val})
                )

            elif qt == question.QuestionType.TRICHOTOMOUS:
                raw_val = request.POST.get(f'question_{question.id}')
                if not raw_val:
                    missing_questions.append(question.order)
                    continue
                try:
                    tri_val = int(raw_val)
                except ValueError:
                    missing_questions.append(question.order)
                    continue
                if tri_val not in (1, 2, 3):
                    missing_questions.append(question.order)
                    continue
                parsed_answers.append((question, tri_val, None, None, '', {}))

            else:
                raw_val = request.POST.get(f'question_{question.id}')
                if not raw_val:
                    missing_questions.append(question.order)
                    continue
                try:
                    likert_val = int(raw_val)
                except ValueError:
                    missing_questions.append(question.order)
                    continue
                if likert_val < 1 or likert_val > 5:
                    missing_questions.append(question.order)
                    continue
                parsed_answers.append((question, likert_val, None, None, '', {}))

        if missing_questions and not auto_submitted:
            messages.error(
                request,
                f'Por favor responde todas las preguntas antes de finalizar (faltan: {", ".join(map(str, missing_questions))}).',
            )
            return render(
                request,
                'assessments/take_assessment.html',
                _build_assessment_render_context(assessment, questions, invitation=invitation),
            )

        with transaction.atomic():
            attempt = TestAttempt.objects.create(
                user=None if invitation is not None else (request.user if request.user.is_authenticated else None),
                assessment=assessment,
                session_key=session_key,
                guest_name=guest_name,
            )
            Answer.objects.bulk_create(
                [
                    Answer(
                        attempt=attempt,
                        question=q,
                        likert_value=likert_val,
                        selected_choice=choice,
                        is_correct=is_correct,
                        text_response=text_resp,
                        response_data=resp_data,
                    )
                    for q, likert_val, choice, is_correct, text_resp, resp_data in parsed_answers
                ]
            )
            score_attempt(attempt, duration_seconds=duration_seconds)

            if invitation is not None:
                invitation.attempt = attempt
                invitation.completed_at = attempt.completed_at or timezone.now()
                invitation.save(update_fields=['attempt', 'completed_at'])

        if invitation is not None:
            snapshot = _build_invitation_snapshot(invitation, attempt)
            recipient_email = invitation.candidate_email or invitation.invited_email
            _send_result_email_with_snapshot(request, attempt, recipient_email, snapshot)
            return render(
                request,
                'assessments/invitation_intro.html',
                {'invitation': invitation, 'just_completed': True},
            )
        elif request.user.is_authenticated and getattr(request.user, 'patient_profile', None) is not None:
            _send_personal_result_email(request, attempt)

        return redirect('assessments:attempt_result', attempt_id=attempt.id)

    return render(
        request,
        'assessments/take_assessment.html',
        _build_assessment_render_context(assessment, questions, invitation=invitation),
    )


def take_assessment(request, slug):
    if request.user.is_authenticated and request.user.is_superuser:
        messages.info(
            request,
            'El perfil de superusuario está destinado al análisis de resultados, estadísticas y control de usuarios.',
        )
        return redirect('assessments:superuser_dashboard')
    if request.user.is_authenticated and getattr(request.user, 'enterprise_profile', None) is not None:
        messages.info(
            request,
            'Las cuentas empresariales envían evaluaciones por correo a sus candidatos desde el Panel Empresarial.',
        )
        return redirect('assessments:enterprise_dashboard')

    assessment = get_object_or_404(Assessment, slug=slug, is_active=True)
    return _take_assessment_flow(request, assessment, invitation=None)


def invitation_entry_view(request, token):
    """Candidate landing page for a unique enterprise test invitation."""
    invitation = get_object_or_404(
        AssessmentInvitation.objects.select_related('enterprise', 'assessment', 'attempt'),
        id=token,
    )
    if invitation.completed_at and invitation.attempt_id:
        return render(
            request,
            'assessments/invitation_intro.html',
            {'invitation': invitation, 'already_completed': True},
        )
    if invitation.is_expired:
        return render(
            request,
            'assessments/invitation_intro.html',
            {'invitation': invitation, 'expired': True},
        )
    if invitation.started_at:
        return redirect('assessments:invitation_take', token=invitation.id)

    if request.method == 'POST':
        form = CandidateInvitationForm(request.POST, initial={'correo': invitation.invited_email})
        if form.is_valid():
            data = form.cleaned_data
            now = timezone.now()
            invitation.candidate_first_name = data['nombre']
            invitation.candidate_last_name = data['apellido']
            invitation.candidate_nationality = data['nacionalidad']
            invitation.candidate_cedula = data['cedula']
            invitation.candidate_birth_date = data['fecha_nacimiento']
            invitation.candidate_age = _calculate_age(data['fecha_nacimiento'])
            invitation.candidate_gender = data['genero']
            invitation.candidate_email = invitation.invited_email
            invitation.started_at = now
            invitation.expires_at = now + timedelta(minutes=invitation.time_limit_minutes)
            invitation.save(
                update_fields=[
                    'candidate_first_name',
                    'candidate_last_name',
                    'candidate_nationality',
                    'candidate_cedula',
                    'candidate_birth_date',
                    'candidate_age',
                    'candidate_gender',
                    'candidate_email',
                    'started_at',
                    'expires_at',
                ]
            )
            return redirect('assessments:invitation_take', token=invitation.id)
    else:
        form = CandidateInvitationForm(initial={'correo': invitation.invited_email})

    return render(
        request,
        'assessments/invitation_intro.html',
        {'invitation': invitation, 'form': form},
    )


def invitation_take_view(request, token):
    """Render and process the timed assessment for a started candidate invitation."""
    invitation = get_object_or_404(
        AssessmentInvitation.objects.select_related('enterprise', 'assessment', 'attempt'),
        id=token,
    )
    if invitation.completed_at and invitation.attempt_id:
        return render(
            request,
            'assessments/invitation_intro.html',
            {'invitation': invitation, 'already_completed': True},
        )
    if not invitation.started_at:
        return redirect('assessments:invitation_entry', token=invitation.id)
    if invitation.is_expired and request.method == 'GET':
        return render(
            request,
            'assessments/invitation_intro.html',
            {'invitation': invitation, 'expired': True},
        )
    return _take_assessment_flow(request, invitation.assessment, invitation=invitation)


def _authorize_attempt_access(request, attempt):
    """Ensure Invitado and Personal users' test results and PDFs remain strictly private,
    while allowing the inviting enterprise to view its candidates' invited results."""
    try:
        invitation = attempt.invitation
    except AssessmentInvitation.DoesNotExist:
        invitation = None

    if invitation is not None:
        if request.user.is_authenticated and (
            request.user.is_superuser or request.user.pk == invitation.enterprise.user_id
        ):
            return None
        if request.session.session_key and request.session.session_key == attempt.session_key:
            return None
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        raise PermissionDenied('Este informe pertenece únicamente al candidato evaluado y a la empresa solicitante.')

    if attempt.user_id is not None and getattr(attempt.user, 'patient_profile', None) is not None:
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.pk != attempt.user_id and not request.user.is_superuser:
            raise PermissionDenied('Este informe es privado y pertenece exclusivamente a su titular.')
    elif attempt.user_id is None and attempt.session_key != 'portfolio-demo':
        if not (request.user.is_authenticated and request.user.is_superuser):
            if request.session.session_key != attempt.session_key:
                raise PermissionDenied('Este informe es privado y pertenece exclusivamente a la sesión que realizó la prueba.')
    return None


def attempt_result(request, attempt_id):
    attempt = get_object_or_404(
        TestAttempt.objects.select_related('assessment', 'user', 'user__patient_profile'),
        id=attempt_id,
        completed_at__isnull=False,
    )
    auth_redirect = _authorize_attempt_access(request, attempt)
    if auth_redirect is not None:
        return auth_redirect
    payload = attempt.results_payload or {}
    dimensions = payload.get('dimensions', [])
    chart_data = {
        'type': payload.get('chart_type', 'radar'),
        'labels': [d.get('short_label') or d.get('name') for d in dimensions],
        'scores': [d.get('score', 0) for d in dimensions],
        'accent': attempt.assessment.accent_color,
    }

    return render(
        request,
        'assessments/result.html',
        {
            'attempt': attempt,
            'assessment': attempt.assessment,
            'payload': payload,
            'dimensions': dimensions,
            'chart_data': chart_data,
        },
    )


def download_attempt_pdf(request, attempt_id):
    """Generate and stream the PDF report for a completed TestAttempt."""
    attempt = get_object_or_404(
        TestAttempt.objects.select_related(
            'assessment', 'user', 'user__patient_profile', 'user__enterprise_profile'
        ),
        id=attempt_id,
        completed_at__isnull=False,
    )
    auth_redirect = _authorize_attempt_access(request, attempt)
    if auth_redirect is not None:
        return auth_redirect
    pdf_bytes = build_attempt_pdf(attempt)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    filename = f'informe-{attempt.assessment.slug}-{str(attempt.id)[:8]}.pdf'
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def demo_result(request):
    """Display a pre-populated Big Five demo report so portfolio visitors can preview results in one click."""
    assessment = get_object_or_404(Assessment, slug='personalidad', is_active=True)
    demo_attempt = (
        TestAttempt.objects.filter(
            assessment=assessment,
            session_key='portfolio-demo',
            completed_at__isnull=False,
        )
        .order_by('-completed_at')
        .first()
    )
    if demo_attempt is None:
        sample_scores = {'O': 5, 'C': 4, 'E': 3, 'A': 4, 'N': 4}
        with transaction.atomic():
            demo_attempt = TestAttempt.objects.create(
                assessment=assessment,
                session_key='portfolio-demo',
                guest_name='Visitante Demo',
            )
            answers = []
            for question in assessment.questions.select_related('dimension'):
                target = sample_scores.get(question.dimension.code, 4)
                raw_val = (6 - target) if question.is_reversed else target
                answers.append(
                    Answer(
                        attempt=demo_attempt,
                        question=question,
                        likert_value=raw_val,
                    )
                )
            Answer.objects.bulk_create(answers)
            score_attempt(demo_attempt, duration_seconds=145)

    return redirect('assessments:attempt_result', attempt_id=demo_attempt.id)


def _safe_next_url(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return next_url
    return None


def _post_auth_redirect(request, user):
    next_url = _safe_next_url(request)
    if next_url:
        return redirect(next_url)
    if user.is_superuser:
        return redirect('assessments:superuser_dashboard')
    if getattr(user, 'enterprise_profile', None) is not None:
        return redirect('assessments:enterprise_dashboard')
    return redirect('assessments:home')


def _mask_email(email: str) -> str:
    if '@' not in email:
        return email
    name_part, domain_part = email.split('@', 1)
    prefix = name_part[:2] if len(name_part) > 2 else name_part[:1]
    return f'{prefix}***@{domain_part}'


def _send_verification_code(email: str, purpose: str = 'register') -> EmailVerificationCode:
    """Invalidate previous unused codes for email, create a unique 6-digit code, and send it."""
    EmailVerificationCode.objects.filter(email__iexact=email, is_used=False).update(is_used=True)
    code = f'{secrets.randbelow(1000000):06d}'
    verification = EmailVerificationCode.objects.create(
        email=email,
        code=code,
        expires_at=timezone.now() + timedelta(minutes=15),
    )
    if purpose == 'password_reset':
        subject = 'Código para restablecer tu contraseña · PsicoTest'
        header_tag = 'PsicoTest · Recuperación de Cuenta'
        email_title = 'Código para Restablecer Contraseña'
        intro_text = (
            'Hola, recibimos una solicitud para restablecer tu contraseña en '
            'PsicoTest. Ingresa el siguiente código de verificación único:'
        )
        ignore_text = (
            'Si no solicitaste restablecer tu contraseña, puedes ignorar este mensaje '
            'y tu clave actual seguirá intacta.'
        )
    else:
        subject = 'Código de verificación de registro · PsicoTest'
        header_tag = 'PsicoTest · Verificación de Registro'
        email_title = 'Código para Completar Registro'
        intro_text = (
            'Hola, para completar tu registro en PsicoTest, '
            'ingresa el siguiente código de verificación único:'
        )
        ignore_text = 'Si no solicitaste este registro, puedes ignorar este mensaje.'

    html_message = render_to_string(
        'assessments/emails/verification_code.html',
        {
            'code': code,
            'email': email,
            'header_tag': header_tag,
            'email_title': email_title,
            'intro_text': intro_text,
            'ignore_text': ignore_text,
        },
    )
    plain_message = strip_tags(html_message)
    send_mail(
        subject=subject,
        message=plain_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        html_message=html_message,
        fail_silently=False,
    )
    return verification


def _serialize_pending_registration(account_type: str, cleaned_data: dict, next_url: str | None) -> dict:
    serialized = {}
    for key, value in cleaned_data.items():
        if isinstance(value, date):
            serialized[key] = value.isoformat()
        else:
            serialized[key] = value
    return {
        'account_type': account_type,
        'next_url': next_url or '',
        'data': serialized,
    }


def register_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('assessments:superuser_dashboard')
        if getattr(request.user, 'enterprise_profile', None) is not None:
            return redirect('assessments:enterprise_dashboard')
        return redirect('assessments:profile')

    account_type = (
        request.POST.get('account_type')
        or request.GET.get('tipo')
        or 'personal'
    )
    if account_type not in ('personal', 'empresarial'):
        account_type = 'personal'

    if request.method == 'POST':
        if account_type == 'empresarial':
            enterprise_form = EnterpriseRegistrationForm(request.POST)
            personal_form = PatientRegistrationForm()
            active_form = enterprise_form
        else:
            personal_form = PatientRegistrationForm(request.POST)
            enterprise_form = EnterpriseRegistrationForm()
            active_form = personal_form

        if active_form.is_valid():
            email = active_form.cleaned_data['correo']
            try:
                _send_verification_code(email)
            except Exception:
                messages.error(
                    request,
                    'No pudimos enviar el código de verificación al correo indicado. Intente nuevamente.',
                )
            else:
                request.session['pending_registration'] = _serialize_pending_registration(
                    account_type=account_type,
                    cleaned_data=active_form.cleaned_data,
                    next_url=_safe_next_url(request),
                )
                request.session['last_verification_sent_at'] = timezone.now().timestamp()
                messages.success(
                    request,
                    f'Enviamos un código de verificación único a {_mask_email(email)}.',
                )
                return redirect('assessments:verify_email')
    else:
        personal_form = PatientRegistrationForm()
        enterprise_form = EnterpriseRegistrationForm()

    return render(
        request,
        'assessments/register.html',
        {
            'account_type': account_type,
            'form': personal_form,
            'enterprise_form': enterprise_form,
            'next': request.GET.get('next', ''),
        },
    )


def verify_email_view(request):
    if request.user.is_authenticated:
        return _post_auth_redirect(request, request.user)

    pending = request.session.get('pending_registration')
    if not pending or not pending.get('data', {}).get('correo'):
        messages.info(request, 'Complete el formulario de registro para recibir su código de verificación.')
        return redirect('assessments:register')

    email = pending['data']['correo']
    account_type = pending.get('account_type', 'personal')

    if request.method == 'POST':
        if request.POST.get('action') == 'resend':
            now_ts = timezone.now().timestamp()
            last_sent = request.session.get('last_verification_sent_at', 0)
            if now_ts - last_sent < 30:
                messages.info(request, 'Por favor espere unos segundos antes de solicitar otro código.')
            else:
                try:
                    _send_verification_code(email)
                    request.session['last_verification_sent_at'] = now_ts
                    messages.success(request, f'Se envió un nuevo código a {_mask_email(email)}.')
                except Exception:
                    messages.error(request, 'No se pudo reenviar el código en este momento.')
            return redirect('assessments:verify_email')

        submitted_code = (request.POST.get('codigo') or '').strip()
        verification = (
            EmailVerificationCode.objects.filter(
                email__iexact=email,
                code=submitted_code,
                is_used=False,
                expires_at__gte=timezone.now(),
            )
            .order_by('-created_at')
            .first()
        )
        if verification is None:
            messages.error(request, 'Código de verificación inválido o expirado.')
            return render(
                request,
                'assessments/verify_email.html',
                {'masked_email': _mask_email(email)},
            )

        form_cls = EnterpriseRegistrationForm if account_type == 'empresarial' else PatientRegistrationForm
        form = form_cls(pending['data'])
        if not form.is_valid():
            messages.error(request, 'Los datos de registro ya no son válidos. Por favor regístrese nuevamente.')
            request.session.pop('pending_registration', None)
            return redirect('assessments:register')

        with transaction.atomic():
            verification.is_used = True
            verification.save(update_fields=['is_used'])
            session_key = request.session.session_key
            user = form.save(session_key=session_key)

        request.session.pop('pending_registration', None)
        request.session.pop('last_verification_sent_at', None)
        login(request, user)
        messages.success(
            request,
            f'Correo verificado. Bienvenido/a, {(user.get_full_name() or user.username).upper()}.',
        )
        next_url = pending.get('next_url')
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return _post_auth_redirect(request, user)

    return render(
        request,
        'assessments/verify_email.html',
        {'masked_email': _mask_email(email)},
    )


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('assessments:superuser_dashboard')
        if getattr(request.user, 'enterprise_profile', None) is not None:
            return redirect('assessments:enterprise_dashboard')
        return redirect('assessments:profile')

    if request.method == 'POST':
        form = PatientLoginForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data['user']
            session_key = request.session.session_key
            if session_key:
                TestAttempt.objects.filter(
                    session_key=session_key,
                    user__isnull=True,
                ).update(user=user)
            login(request, user)
            messages.success(request, f'Sesión iniciada como {(user.get_full_name() or user.username).upper()}.')
            return _post_auth_redirect(request, user)
    else:
        form = PatientLoginForm()

    return render(
        request,
        'assessments/login.html',
        {
            'form': form,
            'next': request.GET.get('next', ''),
        },
    )


def logout_view(request):
    if request.user.is_authenticated:
        logout(request)
        messages.info(request, 'Has cerrado tu sesión.')
    return redirect('assessments:home')


@login_required
def profile_view(request):
    if request.user.is_superuser:
        return redirect('assessments:superuser_dashboard')
    if getattr(request.user, 'enterprise_profile', None) is not None:
        return redirect('assessments:enterprise_dashboard')
    profile = getattr(request.user, 'patient_profile', None)
    attempts = (
        TestAttempt.objects.filter(user=request.user, completed_at__isnull=False)
        .select_related('assessment')
        .order_by('-completed_at')
    )
    return render(
        request,
        'assessments/profile.html',
        {
            'profile': profile,
            'attempts': attempts,
        },
    )


@login_required
def enterprise_dashboard(request):
    enterprise = getattr(request.user, 'enterprise_profile', None)
    if enterprise is None:
        return redirect('assessments:profile')

    if request.method == 'POST':
        form = EnterpriseSendInvitationForm(request.POST)
        if form.is_valid():
            assessment = form.cleaned_data['assessment']
            time_limit_minutes = form.cleaned_data['time_limit_minutes']
            emails = form.cleaned_data['emails_raw']

            sent_count = 0
            failed_emails = []
            for email in emails:
                invitation = AssessmentInvitation.objects.create(
                    enterprise=enterprise,
                    assessment=assessment,
                    invited_email=email,
                    time_limit_minutes=time_limit_minutes,
                )
                invitation_url = request.build_absolute_uri(
                    reverse('assessments:invitation_entry', args=[invitation.id])
                )
                html_message = render_to_string(
                    'assessments/emails/invitation_link.html',
                    {
                        'enterprise': enterprise,
                        'assessment': assessment,
                        'time_limit_minutes': time_limit_minutes,
                        'invitation_url': invitation_url,
                        'invited_email': email,
                    },
                )
                plain_message = strip_tags(html_message)
                try:
                    send_mail(
                        subject=f'Invitación a evaluación psicométrica: {assessment.title} · {enterprise.business_name}',
                        message=plain_message,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[email],
                        html_message=html_message,
                        fail_silently=False,
                    )
                    sent_count += 1
                except Exception:
                    failed_emails.append(email)

            if sent_count:
                messages.success(
                    request,
                    f'Se enviaron {sent_count} invitación(es) única(s) para {assessment.title} ({time_limit_minutes} min).',
                )
            if failed_emails:
                messages.warning(
                    request,
                    f'No se pudo enviar el correo a: {", ".join(failed_emails)}.',
                )
            return redirect('assessments:enterprise_dashboard')
    else:
        form = EnterpriseSendInvitationForm(initial={'time_limit_minutes': 15})

    invitations = list(
        AssessmentInvitation.objects.filter(enterprise=enterprise)
        .select_related('assessment', 'attempt')
        .order_by('-created_at')
    )
    return render(
        request,
        'assessments/enterprise_dashboard.html',
        {
            'enterprise': enterprise,
            'form': form,
            'invitations': invitations,
        },
    )


@login_required
def account_settings_view(request):
    """Allow authenticated users (Personal, Empresarial, Superuser) to update their account data."""
    user = request.user
    patient_profile = getattr(user, 'patient_profile', None)
    enterprise_profile = getattr(user, 'enterprise_profile', None)

    if enterprise_profile is not None:
        mode = 'empresarial'
        initial = {
            'business_name': enterprise_profile.business_name,
            'correo': user.email,
            'phone_number': enterprise_profile.phone_number,
            'landline': enterprise_profile.landline,
            'address': enterprise_profile.address,
        }
        form_cls = EnterpriseSettingsForm
    elif patient_profile is not None:
        mode = 'personal'
        raw_ced = patient_profile.cedula or ''
        ced_digits = ''.join(ch for ch in raw_ced if ch.isdigit())
        nat_prefix = patient_profile.nationality or (raw_ced[0].upper() if raw_ced[:1].upper() in ('V', 'E') else 'V')
        initial = {
            'nacionalidad': nat_prefix if nat_prefix in ('V', 'E') else 'V',
            'cedula': ced_digits,
            'nombre': user.first_name,
            'apellido': user.last_name,
            'fecha_nacimiento': patient_profile.birth_date.isoformat() if patient_profile.birth_date else '',
            'genero': patient_profile.gender,
            'correo': user.email,
        }
        form_cls = PersonalSettingsForm
    else:
        mode = 'superuser'
        initial = {
            'nombre': user.first_name,
            'apellido': user.last_name,
            'correo': user.email,
        }
        form_cls = SuperuserSettingsForm

    if request.method == 'POST':
        form = form_cls(request.POST, user=user)
        if form.is_valid():
            password_changed = bool(form.cleaned_data.get('new_password'))
            form.save()
            if password_changed:
                update_session_auth_hash(request, user)
            messages.success(request, 'Tus datos han sido actualizados correctamente.')
            return redirect('assessments:account_settings')
    else:
        form = form_cls(initial=initial, user=user)

    return render(
        request,
        'assessments/account_settings.html',
        {
            'form': form,
            'mode': mode,
            'enterprise': enterprise_profile,
            'profile': patient_profile,
        },
    )


def password_reset_request_view(request):
    """Step 1 of account recovery: send a 6-digit verification code to the user's email."""
    if request.user.is_authenticated:
        return _post_auth_redirect(request, request.user)

    if request.method == 'POST':
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['correo']
            try:
                _send_verification_code(email, purpose='password_reset')
            except Exception:
                messages.error(
                    request,
                    'No pudimos enviar el código de recuperación al correo indicado. Intente nuevamente.',
                )
            else:
                request.session['reset_email'] = email
                request.session['last_reset_sent_at'] = timezone.now().timestamp()
                messages.success(
                    request,
                    f'Enviamos un código de recuperación único a {_mask_email(email)}.',
                )
                return redirect('assessments:password_reset_verify')
    else:
        form = PasswordResetRequestForm()

    return render(request, 'assessments/password_reset_request.html', {'form': form})


def password_reset_verify_view(request):
    """Step 2 of account recovery: confirm the 6-digit code before allowing password reset."""
    if request.user.is_authenticated:
        return _post_auth_redirect(request, request.user)

    reset_email = request.session.get('reset_email')
    if not reset_email:
        messages.info(request, 'Ingresa tu correo para recibir un código de recuperación.')
        return redirect('assessments:password_reset_request')

    if request.method == 'POST':
        if request.POST.get('action') == 'resend':
            now_ts = timezone.now().timestamp()
            last_sent = request.session.get('last_reset_sent_at', 0)
            if now_ts - last_sent < 30:
                messages.info(request, 'Por favor espere unos segundos antes de solicitar otro código.')
            else:
                try:
                    _send_verification_code(reset_email, purpose='password_reset')
                    request.session['last_reset_sent_at'] = now_ts
                    messages.success(request, f'Se envió un nuevo código a {_mask_email(reset_email)}.')
                except Exception:
                    messages.error(request, 'No se pudo reenviar el código en este momento.')
            return redirect('assessments:password_reset_verify')

        form = PasswordResetCodeForm(request.POST)
        if form.is_valid():
            submitted_code = form.cleaned_data['codigo'].strip()
            verification = (
                EmailVerificationCode.objects.filter(
                    email__iexact=reset_email,
                    code=submitted_code,
                    is_used=False,
                    expires_at__gte=timezone.now(),
                )
                .order_by('-created_at')
                .first()
            )
            if verification is None:
                messages.error(request, 'Código de verificación inválido o expirado.')
            else:
                verification.is_used = True
                verification.save(update_fields=['is_used'])
                request.session['reset_verified_email'] = reset_email
                request.session.pop('reset_email', None)
                request.session.pop('last_reset_sent_at', None)
                messages.success(request, 'Código verificado. Ahora define tu nueva contraseña.')
                return redirect('assessments:password_reset_confirm')
    else:
        form = PasswordResetCodeForm()

    return render(
        request,
        'assessments/password_reset_verify.html',
        {'form': form, 'masked_email': _mask_email(reset_email)},
    )


def password_reset_confirm_view(request):
    """Step 3 of account recovery: set new password after email code confirmation."""
    if request.user.is_authenticated:
        return _post_auth_redirect(request, request.user)

    verified_email = request.session.get('reset_verified_email')
    if not verified_email:
        messages.info(request, 'Primero debes verificar el código enviado a tu correo.')
        return redirect('assessments:password_reset_request')

    if request.method == 'POST':
        form = PasswordResetConfirmForm(request.POST)
        if form.is_valid():
            user = User.objects.filter(email__iexact=verified_email, is_active=True).first()
            if user is None:
                messages.error(request, 'No encontramos una cuenta activa para este correo.')
                request.session.pop('reset_verified_email', None)
                return redirect('assessments:password_reset_request')

            user.set_password(form.cleaned_data['new_password'])
            user.save(update_fields=['password'])
            request.session.pop('reset_verified_email', None)
            messages.success(request, 'Contraseña actualizada. Ya puedes iniciar sesión.')
            return redirect('assessments:login')
    else:
        form = PasswordResetConfirmForm()

    return render(
        request,
        'assessments/password_reset_confirm.html',
        {'form': form, 'masked_email': _mask_email(verified_email)},
    )


def _require_superuser(user):
    if not user.is_superuser:
        raise PermissionDenied('Solo los superusuarios pueden acceder a este módulo.')


@login_required
def superuser_dashboard(request):
    _require_superuser(request.user)
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    last_7_days = now - timedelta(days=7)
    last_30_days = now - timedelta(days=30)

    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    personal_count = PatientProfile.objects.count()
    enterprise_count = EnterpriseProfile.objects.count()
    juridico_count = EnterpriseProfile.objects.filter(
        entity_type=EnterpriseProfile.EntityType.JURIDICO
    ).count()
    firma_personal_count = EnterpriseProfile.objects.filter(
        entity_type=EnterpriseProfile.EntityType.FIRMA_PERSONAL
    ).count()
    superuser_count = User.objects.filter(is_superuser=True).count()

    registered_today = User.objects.filter(date_joined__gte=today_start).count()
    registered_7d = User.objects.filter(date_joined__gte=last_7_days).count()
    registered_30d = User.objects.filter(date_joined__gte=last_30_days).count()

    completed_attempts_qs = TestAttempt.objects.filter(completed_at__isnull=False)
    total_attempts = completed_attempts_qs.count()
    authenticated_attempts = completed_attempts_qs.filter(user__isnull=False).count()
    guest_attempts = completed_attempts_qs.filter(user__isnull=True).count()

    assessment_stats = (
        Assessment.objects.annotate(
            completed_count=Count(
                'attempts',
                filter=Q(attempts__completed_at__isnull=False),
            ),
            avg_score=Avg(
                'attempts__summary_score',
                filter=Q(attempts__completed_at__isnull=False),
            ),
            avg_duration=Avg(
                'attempts__duration_seconds',
                filter=Q(attempts__completed_at__isnull=False),
            ),
        )
        .order_by('order', 'id')
    )

    gender_breakdown = (
        PatientProfile.objects.values('gender')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    gender_labels = dict(PatientProfile.Gender.choices)
    gender_stats = [
        {'label': gender_labels.get(row['gender'], row['gender']), 'total': row['total']}
        for row in gender_breakdown
    ]
    avg_patient_age = PatientProfile.objects.aggregate(avg_age=Avg('age'))['avg_age']

    recent_attempts = (
        completed_attempts_qs.select_related('assessment', 'user', 'user__enterprise_profile')
        .order_by('-completed_at')[:10]
    )
    recent_users = (
        User.objects.select_related('patient_profile', 'enterprise_profile')
        .order_by('-date_joined')[:8]
    )

    return render(
        request,
        'assessments/superuser_dashboard.html',
        {
            'total_users': total_users,
            'active_users': active_users,
            'personal_count': personal_count,
            'enterprise_count': enterprise_count,
            'juridico_count': juridico_count,
            'firma_personal_count': firma_personal_count,
            'superuser_count': superuser_count,
            'registered_today': registered_today,
            'registered_7d': registered_7d,
            'registered_30d': registered_30d,
            'total_attempts': total_attempts,
            'authenticated_attempts': authenticated_attempts,
            'guest_attempts': guest_attempts,
            'assessment_stats': assessment_stats,
            'gender_stats': gender_stats,
            'avg_patient_age': avg_patient_age,
            'recent_attempts': recent_attempts,
            'recent_users': recent_users,
        },
    )


@login_required
def superuser_users(request):
    _require_superuser(request.user)
    query = (request.GET.get('q') or '').strip()
    tipo = (request.GET.get('tipo') or 'todos').strip()

    users_qs = (
        User.objects.select_related('patient_profile', 'enterprise_profile')
        .annotate(
            completed_attempts=Count(
                'attempts',
                filter=Q(attempts__completed_at__isnull=False),
            )
        )
        .order_by('-date_joined')
    )

    if tipo == 'personal':
        users_qs = users_qs.filter(patient_profile__isnull=False)
    elif tipo == 'empresarial':
        users_qs = users_qs.filter(enterprise_profile__isnull=False)
    elif tipo == 'superuser':
        users_qs = users_qs.filter(is_superuser=True)

    if query:
        users_qs = users_qs.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(patient_profile__cedula__icontains=query)
            | Q(enterprise_profile__rif__icontains=query)
            | Q(enterprise_profile__business_name__icontains=query)
        )

    return render(
        request,
        'assessments/superuser_users.html',
        {
            'users_list': users_qs,
            'query': query,
            'tipo': tipo,
            'total_filtered': users_qs.count(),
        },
    )


@login_required
def superuser_toggle_user_active(request, user_id):
    _require_superuser(request.user)
    if request.method != 'POST':
        return redirect('assessments:superuser_users')

    target_user = get_object_or_404(User, pk=user_id)
    if target_user.pk == request.user.pk:
        messages.error(request, 'No puedes desactivar tu propia cuenta de superusuario.')
        return redirect('assessments:superuser_users')

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=['is_active'])
    estado = 'activada' if target_user.is_active else 'desactivada'
    messages.success(request, f'Cuenta {target_user.email or target_user.username} {estado}.')
    return redirect('assessments:superuser_users')


@login_required
def superuser_delete_user(request, user_id):
    _require_superuser(request.user)
    if request.method != 'POST':
        return redirect('assessments:superuser_users')

    target_user = get_object_or_404(User, pk=user_id)
    if target_user.pk == request.user.pk:
        messages.error(request, 'No puedes eliminar tu propia cuenta de superusuario.')
        return redirect('assessments:superuser_users')

    label = target_user.email or target_user.username
    target_user.delete()
    messages.success(request, f'Usuario {label} eliminado del sistema.')
    return redirect('assessments:superuser_users')


@login_required
def superuser_results(request):
    _require_superuser(request.user)
    assessment_slug = (request.GET.get('assessment') or '').strip()
    tipo = (request.GET.get('tipo') or 'todos').strip()
    query = (request.GET.get('q') or '').strip()

    attempts_qs = (
        TestAttempt.objects.filter(completed_at__isnull=False)
        .select_related('assessment', 'user', 'user__patient_profile', 'user__enterprise_profile')
        .order_by('-completed_at')
    )

    if assessment_slug:
        attempts_qs = attempts_qs.filter(assessment__slug=assessment_slug)

    if tipo == 'personal':
        attempts_qs = attempts_qs.filter(user__patient_profile__isnull=False)
    elif tipo == 'empresarial':
        attempts_qs = attempts_qs.filter(user__enterprise_profile__isnull=False)
    elif tipo == 'invitado':
        attempts_qs = attempts_qs.filter(user__isnull=True)

    if query:
        attempts_qs = attempts_qs.filter(
            Q(guest_name__icontains=query)
            | Q(summary_code__icontains=query)
            | Q(user__email__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__enterprise_profile__business_name__icontains=query)
            | Q(user__enterprise_profile__rif__icontains=query)
        )

    aggregates = attempts_qs.aggregate(
        total=Count('id'),
        avg_score=Avg('summary_score'),
        avg_duration=Avg('duration_seconds'),
    )
    assessments_list = Assessment.objects.filter(is_active=True, category=Assessment.Category.PERSONALITY).order_by('order', 'id')

    return render(
        request,
        'assessments/superuser_results.html',
        {
            'attempts': attempts_qs[:100],
            'assessments_list': assessments_list,
            'selected_assessment': assessment_slug,
            'tipo': tipo,
            'query': query,
            'total_results': aggregates['total'] or 0,
            'avg_score': aggregates['avg_score'],
            'avg_duration': aggregates['avg_duration'],
        },
    )
