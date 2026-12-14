import datetime

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Assessment, AssessmentInvitation, EmailVerificationCode, EnterpriseProfile, PatientProfile, TestAttempt

User = get_user_model()


class AssessmentsFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def test_home_displays_three_assessments(self):
        response = self.client.get(reverse('assessments:home'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Test de Inteligencia General · Otis Sencillo (Forma A)')
        self.assertContains(response, 'Marcadores Big Five de Goldberg (IPIP-50)')
        self.assertContains(response, 'Explorador de Intereses Vocacionales (O*NET Interest Profiler · RIASEC)')
        self.assertContains(response, 'Test Conductual DISC')

    def test_iq_test_submission_and_scoring(self):
        iq = Assessment.objects.get(slug='otis')
        post_data = {'guest_name': 'José', 'duration_seconds': '120'}
        for question in iq.questions.prefetch_related('choices'):
            correct_choice = question.choices.get(is_correct=True)
            post_data[f'question_{question.id}'] = str(correct_choice.id)

        response = self.client.post(
            reverse('assessments:take_assessment', args=[iq.slug]),
            data=post_data,
        )
        attempt = TestAttempt.objects.get(assessment=iq)
        self.assertRedirects(
            response,
            reverse('assessments:attempt_result', args=[attempt.id]),
        )
        self.assertEqual(attempt.results_payload['estimated_iq'], 140)
        self.assertEqual(attempt.results_payload['correct_count'], 12)
        self.assertEqual(attempt.summary_code, 'Muy superior')

    def test_big_five_reverses_negative_items(self):
        big_five = Assessment.objects.get(slug='personalidad')
        post_data = {'duration_seconds': '90'}
        # Answer 5 to direct items and 1 to reversed items -> should score 100% across all traits
        for question in big_five.questions.all():
            post_data[f'question_{question.id}'] = '1' if question.is_reversed else '5'

        response = self.client.post(
            reverse('assessments:take_assessment', args=[big_five.slug]),
            data=post_data,
        )
        attempt = TestAttempt.objects.get(assessment=big_five)
        self.assertEqual(response.status_code, 302)
        for dim in attempt.results_payload['dimensions']:
            self.assertEqual(dim['score'], 100.0)

    def test_riasec_generates_holland_code_and_session_history(self):
        riasec = Assessment.objects.get(slug='orientacion-profesional')
        post_data = {'duration_seconds': '95'}
        # Favor I, A, S (5) over R, E, C (1)
        favored = {'I', 'A', 'S'}
        for question in riasec.questions.select_related('dimension'):
            val = '5' if question.dimension.code in favored else '1'
            post_data[f'question_{question.id}'] = val

        response = self.client.post(
            reverse('assessments:take_assessment', args=[riasec.slug]),
            data=post_data,
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=riasec)
        self.assertEqual(set(attempt.results_payload['holland_code'].split('-')), favored)
        self.assertTrue(len(attempt.results_payload['recommended_careers']) > 0)

        # Verify guest session history is hidden on home page when not logged in
        home_response = self.client.get(reverse('assessments:home'))
        self.assertNotContains(home_response, 'Historial de la Sesión Actual')

    def test_incomplete_submission_does_not_create_attempt(self):
        iq = Assessment.objects.get(slug='otis')
        response = self.client.post(
            reverse('assessments:take_assessment', args=[iq.slug]),
            data={'duration_seconds': '10'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(TestAttempt.objects.count(), 0)
        self.assertContains(response, 'Por favor responde todas las preguntas')

    def test_demo_result_redirects_to_populated_report(self):
        response = self.client.get(reverse('assessments:demo_result'), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Visitante Demo')
        self.assertContains(response, 'Intelecto / Apertura')


class PatientRegistrationAndAuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def _valid_registration_payload(self, **overrides):
        data = {
            'nacionalidad': 'V',
            'cedula': '20123456',
            'nombre': 'María',
            'apellido': 'González',
            'fecha_nacimiento': '1998-05-10',
            'genero': 'F',
            'correo': 'maria@clinica.com',
            'password': 'Password123',
            'password_confirm': 'Password123',
        }
        data.update(overrides)
        return data

    def _register_and_verify(self, payload, follow=True):
        self.client.post(reverse('assessments:register'), data=payload)
        token = EmailVerificationCode.objects.filter(
            email__iexact=payload['correo'],
            is_used=False,
        ).latest('created_at')
        return self.client.post(
            reverse('assessments:verify_email'),
            data={'codigo': token.code},
            follow=follow,
        )

    def test_register_personal_patient_sends_unique_code_and_verifies(self):
        reg_resp = self.client.post(
            reverse('assessments:register'),
            data=self._valid_registration_payload(),
        )
        self.assertRedirects(reg_resp, reverse('assessments:verify_email'))
        self.assertEqual(User.objects.filter(email='maria@clinica.com').count(), 0)
        self.assertEqual(len(mail.outbox), 1)

        token = EmailVerificationCode.objects.get(email='maria@clinica.com')
        self.assertEqual(len(token.code), 6)
        self.assertIn(token.code, mail.outbox[0].body)

        bad_resp = self.client.post(
            reverse('assessments:verify_email'),
            data={'codigo': '000000' if token.code != '000000' else '111111'},
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(bad_resp, 'Código de verificación inválido o expirado.')

        verify_resp = self.client.post(
            reverse('assessments:verify_email'),
            data={'codigo': token.code},
            follow=True,
        )
        self.assertEqual(verify_resp.status_code, 200)
        token.refresh_from_db()
        self.assertTrue(token.is_used)

        user = User.objects.get(email='maria@clinica.com')
        self.assertEqual(user.first_name, 'MARÍA')
        self.assertEqual(user.last_name, 'GONZÁLEZ')
        self.assertTrue(user.has_usable_password())

        profile = PatientProfile.objects.get(user=user)
        self.assertEqual(profile.birth_date, datetime.date(1998, 5, 10))
        self.assertGreaterEqual(profile.age, 27)
        self.assertEqual(profile.gender, 'F')
        self.assertEqual(profile.nationality, 'V')
        self.assertEqual(profile.cedula, 'V20123456')
        self.assertContains(verify_resp, 'MARÍA GONZÁLEZ')

    def test_rejects_invalid_birth_dates(self):
        old_date_resp = self.client.post(
            reverse('assessments:register'),
            data=self._valid_registration_payload(fecha_nacimiento='1910-01-01'),
        )
        self.assertEqual(old_date_resp.status_code, 200)
        self.assertContains(old_date_resp, 'La fecha no puede ser anterior al 01/01/1920.')

        future_date = (datetime.date.today() + datetime.timedelta(days=5)).isoformat()
        future_resp = self.client.post(
            reverse('assessments:register'),
            data=self._valid_registration_payload(fecha_nacimiento=future_date),
        )
        self.assertEqual(future_resp.status_code, 200)
        self.assertContains(future_resp, 'La fecha no puede ser posterior a la fecha actual.')

    def test_duplicate_email_is_rejected(self):
        self._register_and_verify(
            self._valid_registration_payload(
                nombre='Carlos',
                apellido='Pérez',
                fecha_nacimiento='1992-03-15',
                correo='carlos@clinica.com',
                genero='M',
            )
        )
        self.client.get(reverse('assessments:logout'))

        dup_email = self.client.post(
            reverse('assessments:register'),
            data=self._valid_registration_payload(
                cedula='20999888',
                nombre='Otro',
                apellido='Usuario',
                correo='CARLOS@clinica.com',
                genero='M',
            ),
        )
        self.assertEqual(dup_email.status_code, 200)
        self.assertContains(dup_email, 'Ya existe un paciente registrado con este correo')

    def test_login_by_email_and_password_links_demographics(self):
        self._register_and_verify(
            self._valid_registration_payload(
                nombre='Ana',
                apellido='Rojas',
                fecha_nacimiento='1995-01-10',
                correo='ana@clinica.com',
            )
        )
        self.client.get(reverse('assessments:logout'))

        bad_login = self.client.post(
            reverse('assessments:login'),
            data={'correo': 'ana@clinica.com', 'password': 'WrongPassword'},
        )
        self.assertEqual(bad_login.status_code, 200)
        self.assertContains(bad_login, 'Correo electrónico o contraseña incorrectos.')

        login_resp = self.client.post(
            reverse('assessments:login'),
            data={'correo': 'ANA@clinica.com', 'password': 'Password123'},
            follow=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, 'ANA ROJAS')

        iq = Assessment.objects.get(slug='otis')
        post_data = {'duration_seconds': '80'}
        for question in iq.questions.prefetch_related('choices'):
            correct_choice = question.choices.get(is_correct=True)
            post_data[f'question_{question.id}'] = str(correct_choice.id)

        mail.outbox.clear()
        result_resp = self.client.post(
            reverse('assessments:take_assessment', args=[iq.slug]),
            data=post_data,
            follow=True,
        )
        self.assertEqual(result_resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=iq)
        self.assertEqual(attempt.user.email, 'ana@clinica.com')
        self.assertIsNotNone(attempt.result_email_sent_at)
        self.assertEqual(attempt.result_email_error, '')
        self.assertEqual(attempt.patient_snapshot['nombre_completo'], 'ANA ROJAS')
        self.assertEqual(attempt.patient_snapshot['correo'], 'ana@clinica.com')
        self.assertEqual(attempt.patient_snapshot['test_titulo'], iq.title)
        self.assertTrue(attempt.patient_snapshot['fecha_hora_completado'])

        # Email sent to Personal user with personal data and PDF link
        self.assertEqual(len(mail.outbox), 1)
        sent_email = mail.outbox[0]
        self.assertEqual(sent_email.to, ['ana@clinica.com'])
        pdf_path = reverse('assessments:attempt_pdf', args=[attempt.id])
        self.assertIn(pdf_path, sent_email.alternatives[0][0])
        self.assertIn('ANA ROJAS', sent_email.body)
        self.assertIn(iq.title, sent_email.body)

        # PDF endpoint returns valid downloadable PDF
        pdf_resp = self.client.get(pdf_path)
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertIn('attachment;', pdf_resp['Content-Disposition'])
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-1.4'))

        profile_resp = self.client.get(reverse('assessments:profile'))
        self.assertEqual(profile_resp.status_code, 200)
        self.assertContains(profile_resp, 'ANA ROJAS')
        self.assertContains(profile_resp, iq.title)

    def test_profile_requires_authentication(self):
        resp = self.client.get(reverse('assessments:profile'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse('assessments:login'), resp.url)


class EnterpriseRegistrationAndMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def _valid_enterprise_payload(self, **overrides):
        data = {
            'account_type': 'empresarial',
            'entity_type': 'juridico',
            'rif': 'j-123456789',
            'business_name': 'Inversiones PsicoTest C.A.',
            'correo': 'rrhh@psicotest.com',
            'phone_number': '04141234567',
            'landline': '02127654321',
            'address': 'Av. Francisco de Miranda, Caracas',
            'password': 'Password123',
            'password_confirm': 'Password123',
        }
        data.update(overrides)
        return data

    def _register_and_verify_enterprise(self, payload, follow=True):
        self.client.post(reverse('assessments:register'), data=payload)
        token = EmailVerificationCode.objects.filter(
            email__iexact=payload['correo'],
            is_used=False,
        ).latest('created_at')
        return self.client.post(
            reverse('assessments:verify_email'),
            data={'codigo': token.code},
            follow=follow,
        )

    def test_register_juridico_enterprise_creates_profile_and_shows_distinct_menu(self):
        resp = self._register_and_verify_enterprise(self._valid_enterprise_payload())
        self.assertEqual(resp.status_code, 200)
        user = User.objects.get(email='rrhh@psicotest.com')
        self.assertEqual(user.username, 'j123456789')
        enterprise = EnterpriseProfile.objects.get(user=user)
        self.assertEqual(enterprise.rif, 'J123456789')
        self.assertEqual(enterprise.entity_type, 'juridico')
        self.assertEqual(enterprise.phone_number, '04141234567')
        self.assertEqual(enterprise.landline, '02127654321')
        self.assertEqual(enterprise.address, 'Av. Francisco de Miranda, Caracas')

        # Distinct enterprise menu & dashboard
        self.assertContains(resp, 'Panel Empresarial')
        self.assertContains(resp, 'Portal Empresarial')
        self.assertNotContains(resp, 'Batería de Tests')
        self.assertContains(resp, 'Enviar Evaluación a Candidatos')
        self.assertContains(resp, 'Inversiones PsicoTest C.A.')

    def test_register_firma_personal_requires_v_or_e_with_nine_digits(self):
        bad_resp = self.client.post(
            reverse('assessments:register'),
            data=self._valid_enterprise_payload(
                entity_type='firma_personal',
                rif='V12345678',  # 8 digits instead of 9
            ),
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(
            bad_resp,
            'El RIF para Firma Personal debe comenzar con V o E seguido de 9 dígitos numéricos.',
        )

        ok_resp = self._register_and_verify_enterprise(
            self._valid_enterprise_payload(
                entity_type='firma_personal',
                rif='V123456789',
                correo='firma@psicotest.com',
            ),
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertTrue(EnterpriseProfile.objects.filter(rif='V123456789').exists())

    def test_rejects_invalid_juridico_rif(self):
        bad_rif = self.client.post(
            reverse('assessments:register'),
            data=self._valid_enterprise_payload(rif='V12345678'),
        )
        self.assertEqual(bad_rif.status_code, 200)
        self.assertContains(
            bad_rif,
            'El RIF para Persona Jurídica debe comenzar con J, G o C seguido de entre 7 y 9 dígitos numéricos.',
        )

    def test_enterprise_login_by_email_and_password_redirects_to_enterprise_dashboard(self):
        self._register_and_verify_enterprise(self._valid_enterprise_payload())
        self.client.get(reverse('assessments:logout'))

        login_resp = self.client.post(
            reverse('assessments:login'),
            data={'correo': 'rrhh@psicotest.com', 'password': 'Password123'},
            follow=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, 'Panel Empresarial')
        self.assertContains(login_resp, 'Inversiones PsicoTest C.A.')


class SuperuserDashboardAndUsersModuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username='pruebasjl2490',
            email='pruebasjl2490@gmail.com',
            password='pruebasjl2490',
        )
        self.personal_user = User.objects.create_user(
            username='maria',
            first_name='María',
            last_name='González',
            email='maria@clinica.com',
            password='Password123',
        )
        PatientProfile.objects.create(
            user=self.personal_user,
            age=28,
            birth_date=datetime.date(1998, 5, 10),
            gender='F',
        )
        self.enterprise_user = User.objects.create_user(
            username='j123456789',
            first_name='Empresa Demo C.A.',
            email='empresa@demo.com',
            password='Password123',
        )
        EnterpriseProfile.objects.create(
            user=self.enterprise_user,
            entity_type='juridico',
            rif='J123456789',
            business_name='Empresa Demo C.A.',
        )

    def test_non_superuser_is_forbidden(self):
        self.client.force_login(self.personal_user)
        resp_dash = self.client.get(reverse('assessments:superuser_dashboard'))
        resp_users = self.client.get(reverse('assessments:superuser_users'))
        self.assertEqual(resp_dash.status_code, 403)
        self.assertEqual(resp_users.status_code, 403)

    def test_superuser_login_redirects_to_detailed_stats_and_menu(self):
        resp = self.client.post(
            reverse('assessments:login'),
            data={'correo': 'pruebasjl2490@gmail.com', 'password': 'pruebasjl2490'},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Administración General')
        self.assertContains(resp, 'Estadísticas Generales del Sistema')
        self.assertContains(resp, 'Análisis de Resultados')
        self.assertContains(resp, 'Control de Usuarios')
        self.assertContains(resp, 'Empresa Demo C.A.')
        self.assertContains(resp, 'MARÍA GONZÁLEZ')

    def test_superuser_cannot_take_assessments_and_home_redirects(self):
        self.client.force_login(self.superuser)
        home_resp = self.client.get(reverse('assessments:home'))
        self.assertRedirects(home_resp, reverse('assessments:superuser_dashboard'))

        take_resp = self.client.get(reverse('assessments:take_assessment', args=['otis']))
        self.assertRedirects(take_resp, reverse('assessments:superuser_dashboard'))

    def test_superuser_results_analysis_filters(self):
        iq = Assessment.objects.get(slug='otis')
        attempt = TestAttempt.objects.create(
            user=self.personal_user,
            assessment=iq,
            summary_score=85.0,
            summary_code='Superior',
            duration_seconds=110,
            completed_at=datetime.datetime.now(datetime.timezone.utc),
        )
        self.client.force_login(self.superuser)
        res_resp = self.client.get(
            reverse('assessments:superuser_results'),
            data={'assessment': 'otis', 'tipo': 'personal', 'q': 'maria'},
        )
        self.assertEqual(res_resp.status_code, 200)
        self.assertContains(res_resp, 'MARÍA GONZÁLEZ')
        self.assertContains(res_resp, 'Superior')
        self.assertContains(res_resp, str(attempt.id))

    def test_superuser_users_module_filters_toggles_and_deletes(self):
        self.client.force_login(self.superuser)

        emp_resp = self.client.get(
            reverse('assessments:superuser_users'),
            data={'tipo': 'empresarial', 'q': 'J123456789'},
        )
        self.assertEqual(emp_resp.status_code, 200)
        self.assertContains(emp_resp, 'Empresa Demo C.A.')
        self.assertNotContains(emp_resp, 'maria@clinica.com')

        toggle_resp = self.client.post(
            reverse('assessments:superuser_toggle_user_active', args=[self.personal_user.pk]),
            follow=True,
        )
        self.assertEqual(toggle_resp.status_code, 200)
        self.personal_user.refresh_from_db()
        self.assertFalse(self.personal_user.is_active)

        # Cannot deactivate self
        self.client.post(
            reverse('assessments:superuser_toggle_user_active', args=[self.superuser.pk]),
        )
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_active)

        # Delete another user, but cannot delete self
        self.client.post(
            reverse('assessments:superuser_delete_user', args=[self.personal_user.pk]),
        )
        self.assertFalse(User.objects.filter(pk=self.personal_user.pk).exists())

        self.client.post(
            reverse('assessments:superuser_delete_user', args=[self.superuser.pk]),
        )
        self.assertTrue(User.objects.filter(pk=self.superuser.pk).exists())


class AccountSettingsAndRecoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def setUp(self):
        self.user = User.objects.create_user(
            username='maria_cfg',
            first_name='María',
            last_name='González',
            email='maria@clinica.com',
            password='OldPassword123',
        )
        PatientProfile.objects.create(
            user=self.user,
            age=28,
            birth_date=datetime.date(1998, 5, 10),
            gender='F',
        )

    def test_navbar_omits_metodologia_and_informe_de_muestra(self):
        resp = self.client.get(reverse('assessments:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '>Metodología<')
        self.assertNotContains(resp, '>Informe de Muestra<')

    def test_personal_user_can_update_data_and_password_in_settings(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('assessments:account_settings'),
            data={
                'nacionalidad': 'E',
                'cedula': '84111222',
                'nombre': 'María José',
                'apellido': 'González',
                'fecha_nacimiento': '1997-04-12',
                'genero': 'F',
                'correo': 'mariajose@clinica.com',
                'new_password': 'NewPassword123',
                'new_password_confirm': 'NewPassword123',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Tus datos han sido actualizados correctamente.')
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'MARÍA JOSÉ')
        self.assertEqual(self.user.email, 'mariajose@clinica.com')
        self.assertEqual(self.user.patient_profile.nationality, 'E')
        self.assertEqual(self.user.patient_profile.cedula, 'E84111222')
        self.assertTrue(self.user.check_password('NewPassword123'))

    def test_account_recovery_via_email_code_updates_password(self):
        # Cannot access step 3 without confirming code first
        direct_confirm = self.client.get(reverse('assessments:password_reset_confirm'))
        self.assertRedirects(direct_confirm, reverse('assessments:password_reset_request'))

        mail.outbox.clear()
        req_resp = self.client.post(
            reverse('assessments:password_reset_request'),
            data={'correo': 'maria@clinica.com'},
        )
        self.assertRedirects(req_resp, reverse('assessments:password_reset_verify'))
        self.assertEqual(len(mail.outbox), 1)

        token = EmailVerificationCode.objects.get(email='maria@clinica.com', is_used=False)
        self.assertIn(token.code, mail.outbox[0].body)
        self.assertIn('restablecer tu contraseña', mail.outbox[0].body)

        # Wrong code is rejected and does not advance to password reset
        bad_verify = self.client.post(
            reverse('assessments:password_reset_verify'),
            data={'codigo': '000000' if token.code != '000000' else '111111'},
        )
        self.assertEqual(bad_verify.status_code, 200)
        self.assertContains(bad_verify, 'Código de verificación inválido o expirado.')

        # Valid code confirms and redirects to step 3
        verify_resp = self.client.post(
            reverse('assessments:password_reset_verify'),
            data={'codigo': token.code},
        )
        self.assertRedirects(verify_resp, reverse('assessments:password_reset_confirm'))
        token.refresh_from_db()
        self.assertTrue(token.is_used)

        confirm_resp = self.client.post(
            reverse('assessments:password_reset_confirm'),
            data={
                'new_password': 'RecoveredPassword123',
                'new_password_confirm': 'RecoveredPassword123',
            },
            follow=True,
        )
        self.assertEqual(confirm_resp.status_code, 200)
        self.assertContains(confirm_resp, 'Contraseña actualizada.')

        login_resp = self.client.post(
            reverse('assessments:login'),
            data={'correo': 'maria@clinica.com', 'password': 'RecoveredPassword123'},
            follow=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertContains(login_resp, 'MARÍA GONZÁLEZ')

    def test_personal_test_results_and_pdf_are_private(self):
        iq = Assessment.objects.get(slug='otis')
        attempt = TestAttempt.objects.create(
            user=self.user,
            assessment=iq,
            summary_score=90.0,
            summary_code='Superior',
            completed_at=datetime.datetime.now(datetime.timezone.utc),
        )
        result_url = reverse('assessments:attempt_result', args=[attempt.id])
        pdf_url = reverse('assessments:attempt_pdf', args=[attempt.id])

        # Anonymous visitor -> redirected to login
        self.assertEqual(self.client.get(result_url).status_code, 302)
        self.assertEqual(self.client.get(pdf_url).status_code, 302)

        # Another Personal user -> 403 Forbidden
        other_user = User.objects.create_user(
            username='otro_personal',
            email='otro@clinica.com',
            password='Password123',
        )
        PatientProfile.objects.create(
            user=other_user,
            age=30,
            birth_date=datetime.date(1996, 1, 1),
            gender='M',
        )
        self.client.force_login(other_user)
        self.assertEqual(self.client.get(result_url).status_code, 403)
        self.assertEqual(self.client.get(pdf_url).status_code, 403)

        # Enterprise user -> 403 Forbidden
        ent_user = User.objects.create_user(
            username='j99999999',
            email='ent@empresa.com',
            password='Password123',
        )
        EnterpriseProfile.objects.create(
            user=ent_user,
            entity_type='juridico',
            rif='J99999999',
            business_name='Empresa Privada C.A.',
        )
        self.client.force_login(ent_user)
        self.assertEqual(self.client.get(result_url).status_code, 403)
        self.assertEqual(self.client.get(pdf_url).status_code, 403)

        # Owner -> 200 OK
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(result_url).status_code, 200)
        self.assertEqual(self.client.get(pdf_url).status_code, 200)


class ExtendedPsychometricTestsSuite(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def test_all_11_real_psychometric_tests_are_seeded(self):
        expected_slugs = {
            'otis', 'personalidad', 'orientacion-profesional',
            'disc', 'cleaver', '16pf', 'ipv',
            'raven', 'domino', 'wonderlic', 'terman-merrill',
        }
        actual_slugs = set(Assessment.objects.values_list('slug', flat=True))
        self.assertEqual(actual_slugs, expected_slugs)

    def test_disc_forced_choice_submission_and_scoring(self):
        disc = Assessment.objects.get(slug='disc')
        post_data = {'duration_seconds': '120'}
        for q in disc.questions.all():
            post_data[f'question_{q.id}_most'] = 'D'
            post_data[f'question_{q.id}_least'] = 'C'
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['disc']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=disc)
        self.assertIn('Perfil D/', attempt.summary_code)
        self.assertEqual(attempt.results_payload['dimensions'][0]['score'], 100.0)

    def test_cleaver_computes_t_m_l_validity_and_combination(self):
        cleaver = Assessment.objects.get(slug='cleaver')
        post_data = {'duration_seconds': '180'}
        for q in cleaver.questions.all():
            post_data[f'question_{q.id}_most'] = 'D'
            post_data[f'question_{q.id}_least'] = 'S'
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['cleaver']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=cleaver)
        cp = attempt.results_payload['cleaver_profile']
        self.assertTrue(cp['is_valid'])
        self.assertEqual(cp['sum_t'], 0)
        self.assertEqual(cp['combination']['name'], 'Empuje')
        self.assertContains(resp, 'Diagnóstico Técnico Cleaver (T · M · L)')

    def test_ipv_trichotomous_computes_dgv_receptividad_and_agresividad(self):
        ipv = Assessment.objects.get(slug='ipv')
        post_data = {'duration_seconds': '150'}
        for q in ipv.questions.all():
            post_data[f'question_{q.id}'] = '1' if q.is_reversed else '3'
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['ipv']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=ipv)
        indices = attempt.results_payload['ipv_indices']
        self.assertEqual(indices['dgv'], 100.0)
        self.assertEqual(indices['dgv_decatipo'], 10)
        self.assertEqual(indices['r_decatipo'], 10)
        self.assertEqual(indices['a_decatipo'], 10)
        self.assertEqual([g['code'] for g in indices['general_dimensions']], ['DGV', 'R', 'A'])
        self.assertTrue(all(d['decatipo'] == 10 for d in attempt.results_payload['dimensions']))
        self.assertContains(resp, 'Disposición General (DGV)')
        self.assertContains(resp, 'DE 10/10')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'DIMENSIONES GENERALES', pdf_resp.content)
        self.assertIn(b'PERFIL DE RESULTADOS', pdf_resp.content)
        self.assertIn(b'9 RASGOS DE PERSONALIDAD', pdf_resp.content)

    def test_raven_domino_wonderlic_terman_scoring(self):
        for slug in ('raven', 'domino', 'wonderlic', 'terman-merrill'):
            test_obj = Assessment.objects.get(slug=slug)
            post_data = {'duration_seconds': '100'}
            for q in test_obj.questions.prefetch_related('choices'):
                correct = q.choices.get(is_correct=True)
                post_data[f'question_{q.id}'] = str(correct.id)
            resp = self.client.post(
                reverse('assessments:take_assessment', args=[slug]),
                data=post_data,
                follow=True,
            )
            self.assertEqual(resp.status_code, 200)
            attempt = TestAttempt.objects.get(assessment=test_obj)
            self.assertEqual(attempt.results_payload['estimated_iq'], 140)

    def test_raven_official_percentile_rank_discrepancy_and_pdf(self):
        raven = Assessment.objects.get(slug='raven')
        post_data = {'duration_seconds': '240'}
        for q in raven.questions.prefetch_related('choices'):
            correct = q.choices.get(is_correct=True)
            post_data[f'question_{q.id}'] = str(correct.id)
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['raven']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=raven)
        rp = attempt.results_payload['raven_profile']
        self.assertEqual(rp['score_60'], 60)
        self.assertEqual(rp['percentile'], 99)
        self.assertEqual(rp['rank'], 'I')
        self.assertEqual(rp['diagnosis'], 'Superior')
        self.assertTrue(rp['is_consistent'])
        self.assertEqual([r['series'] for r in rp['discrepancy_rows']], ['A', 'B', 'C', 'D', 'E'])
        self.assertContains(resp, 'Protocolo Oficial de Raven')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'PROTOCOLO OFICIAL RAVEN', pdf_resp.content)
        self.assertIn(b'TABLA DE DISCREPANCIA', pdf_resp.content)
        self.assertIn(b'SERIE', pdf_resp.content)

    def test_domino_official_percentile_rank_and_pdf(self):
        domino = Assessment.objects.get(slug='domino')
        post_data = {'duration_seconds': '300'}
        for q in domino.questions.prefetch_related('choices'):
            correct = q.choices.get(is_correct=True)
            post_data[f'question_{q.id}'] = str(correct.id)
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['domino']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=domino)
        dp = attempt.results_payload['domino_profile']
        self.assertEqual(dp['score_44'], 44)
        self.assertEqual(dp['percentile'], 99)
        self.assertEqual(dp['rank'], 'I')
        self.assertEqual(dp['diagnosis'], 'Superior')
        self.assertContains(resp, 'Protocolo Oficial Dominó (D-48 / D-70 · Factor G)')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'D-48 / D-70', pdf_resp.content)
        self.assertIn(b'PRINCIPIO', pdf_resp.content)

    def test_wonderlic_official_age_adjustment_diagnosis_and_pdf(self):
        wonderlic = Assessment.objects.get(slug='wonderlic')
        post_data = {'duration_seconds': '480'}
        for q in wonderlic.questions.prefetch_related('choices'):
            correct = q.choices.get(is_correct=True)
            post_data[f'question_{q.id}'] = str(correct.id)
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['wonderlic']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=wonderlic)
        wp = attempt.results_payload['wonderlic_profile']
        self.assertEqual(wp['raw_score'], 30)
        self.assertEqual(wp['errors_count'], 0)
        self.assertEqual(wp['score_50'], 50)
        self.assertEqual(wp['corrected_score'], 50)
        self.assertEqual(wp['diagnosis'], 'Muy Superior')
        self.assertContains(resp, 'Protocolo Oficial Wonderlic (Forma A')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'PROTOCOLO OFICIAL WONDERLIC', pdf_resp.content)
        self.assertIn(b'FACTOR COGNITIVO', pdf_resp.content)

    def test_terman_official_ci_series_levels_and_pdf(self):
        terman = Assessment.objects.get(slug='terman-merrill')
        post_data = {'duration_seconds': '600'}
        for q in terman.questions.prefetch_related('choices'):
            correct = q.choices.get(is_correct=True)
            post_data[f'question_{q.id}'] = str(correct.id)
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['terman-merrill']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=terman)
        tp = attempt.results_payload['terman_profile']
        self.assertEqual(tp['score_207'], 207)
        self.assertEqual(tp['terman_ci'], 130)
        self.assertEqual(tp['diagnosis'], 'Inteligencia Sobresaliente')
        self.assertEqual(tp['learning_capacity'], 'Superior')
        self.assertEqual(len(tp['series_rows']), 10)
        self.assertTrue(all(sr['level_code'] == 'M.A.' for sr in tp['series_rows']))
        self.assertContains(resp, 'Protocolo Oficial Terman-Merrill (10 Series)')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'PROTOCOLO OFICIAL TERMAN-MERRILL', pdf_resp.content)
        self.assertIn(b'RENDIMIENTO INDIVIDUAL', pdf_resp.content)
        self.assertIn(b'INTERPRETACI', pdf_resp.content)

    def test_scientific_info_page_renders_all_references_and_links(self):
        resp = self.client.get(reverse('assessments:scientific_info'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Respaldo Científico, Tesis y Documentación Real')
        self.assertContains(resp, 'https://www.cop.es/uploads/pdf/16pf5.pdf')
        self.assertContains(resp, 'https://ipip.ori.org/new_ipip-50-item-scale.htm')
        self.assertContains(resp, 'https://www.onetcenter.org/IP.html')
        self.assertContains(resp, 'https://www.psychaanalyse.com/pdf/test_terman_merril_espanol.pdf')
        self.assertContains(resp, 'https://dialnet.unirioja.es/descarga/articulo/6123420.pdf')

    def test_system_purpose_page_renders(self):
        resp = self.client.get(reverse('assessments:system_purpose'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '¿Para qué sirve PsicoTest?')
        self.assertContains(resp, 'Empresas y Recursos Humanos')
        self.assertContains(resp, 'Personas / Evaluados')
        self.assertContains(resp, 'Psicólogos y Consultores')

    def test_16pf5_computes_decatipos_response_styles_globals_and_pdf(self):
        pf16 = Assessment.objects.get(slug='16pf')
        post_data = {'duration_seconds': '300'}
        for q in pf16.questions.prefetch_related('choices'):
            if q.question_type == 'multiple_choice':
                post_data[f'question_{q.id}'] = str(q.choices.get(is_correct=True).id)
            else:
                post_data[f'question_{q.id}'] = '1' if q.is_reversed else '3'
        resp = self.client.post(
            reverse('assessments:take_assessment', args=['16pf']),
            data=post_data,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        attempt = TestAttempt.objects.get(assessment=pf16)
        dims = attempt.results_payload['dimensions']
        self.assertEqual(len(dims), 16)
        self.assertTrue(all(d['decatipo'] == 10 and d['level'] == 'Polo alto (+)' for d in dims))
        self.assertTrue(all(d['low_pole'] and d['high_pole'] for d in dims))

        profile = attempt.results_payload['pf16_profile']
        self.assertEqual([s['code'] for s in profile['response_styles']], ['MI', 'IN', 'AQ'])
        self.assertEqual(
            [g['code'] for g in profile['global_dimensions']],
            ['Ext', 'Ans', 'Dur', 'Ind', 'AuC'],
        )
        self.assertContains(resp, 'Interpretación Oficial 16PF-5 (COP / TEA Ediciones)')

        pdf_resp = self.client.get(reverse('assessments:attempt_pdf', args=[attempt.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))
        self.assertIn(b'ESTILOS DE RESPUESTA', pdf_resp.content)
        self.assertIn(b'DIMENSIONES GLOBALES', pdf_resp.content)
        self.assertIn(b'RASGOS DE PRIMER ORDEN', pdf_resp.content)

    def test_16pf5_detects_acquiescence_bias_when_answering_all_yes(self):
        pf16 = Assessment.objects.get(slug='16pf')
        post_data = {'duration_seconds': '120'}
        for q in pf16.questions.prefetch_related('choices'):
            if q.question_type == 'multiple_choice':
                post_data[f'question_{q.id}'] = str(q.choices.first().id)
            else:
                post_data[f'question_{q.id}'] = '3'
        self.client.post(
            reverse('assessments:take_assessment', args=['16pf']),
            data=post_data,
            follow=True,
        )
        attempt = TestAttempt.objects.get(assessment=pf16)
        profile = attempt.results_payload['pf16_profile']
        self.assertFalse(profile['is_valid'])
        aq = next(s for s in profile['response_styles'] if s['code'] == 'AQ')
        self.assertEqual(aq['status'], 'warning')


class EnterpriseInvitationFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_assessments')

    def _create_enterprise(self, email='empresa@test.com', rif='J123456789', name='CLÍNICA NORTE C.A.'):
        user = User.objects.create_user(
            username='emp_user',
            email=email,
            password='Password123!',
            first_name=name,
        )
        enterprise = EnterpriseProfile.objects.create(
            user=user,
            entity_type=EnterpriseProfile.EntityType.JURIDICO,
            rif=rif,
            business_name=name,
            phone_number='04141234567',
            address='Av. Principal',
        )
        return user, enterprise

    def test_enterprise_cannot_take_assessments_directly(self):
        emp_user, _ = self._create_enterprise()
        self.client.force_login(emp_user)

        home_resp = self.client.get(reverse('assessments:home'))
        self.assertRedirects(home_resp, reverse('assessments:enterprise_dashboard'))

        take_resp = self.client.get(reverse('assessments:take_assessment', args=['personalidad']))
        self.assertRedirects(take_resp, reverse('assessments:enterprise_dashboard'))

        dash_resp = self.client.get(reverse('assessments:enterprise_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertNotContains(dash_resp, 'Batería de Tests')
        self.assertNotContains(dash_resp, 'Aplicar Evaluación')

    def test_enterprise_sends_invitations_with_custom_time_limit_and_email_list(self):
        emp_user, enterprise = self._create_enterprise()
        self.client.force_login(emp_user)
        assessment = Assessment.objects.get(slug='disc')

        mail.outbox.clear()
        resp = self.client.post(
            reverse('assessments:enterprise_dashboard'),
            data={
                'assessment': str(assessment.id),
                'time_limit_minutes': '20',
                'emails_raw': 'cand1@example.com, cand2@example.com',
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        invitations = AssessmentInvitation.objects.filter(enterprise=enterprise).order_by('invited_email')
        self.assertEqual(invitations.count(), 2)
        self.assertEqual(list(invitations.values_list('invited_email', flat=True)), ['cand1@example.com', 'cand2@example.com'])
        self.assertTrue(all(inv.time_limit_minutes == 20 for inv in invitations))
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn(str(invitations[0].id), mail.outbox[0].body)

    def test_candidate_invitation_full_flow_notices_uppercase_email_and_enterprise_access(self):
        emp_user, enterprise = self._create_enterprise()
        assessment = Assessment.objects.get(slug='otis')
        invitation = AssessmentInvitation.objects.create(
            enterprise=enterprise,
            assessment=assessment,
            invited_email='aspirante@example.com',
            time_limit_minutes=25,
        )

        # 1. Candidate opens unique link and sees both notices + 5-field form
        entry_url = reverse('assessments:invitation_entry', args=[invitation.id])
        entry_resp = self.client.get(entry_url)
        self.assertEqual(entry_resp.status_code, 200)
        self.assertContains(entry_resp, '25 minutos')
        self.assertContains(entry_resp, enterprise.business_name)
        self.assertNotContains(entry_resp, 'Ingresar')
        self.assertNotContains(entry_resp, 'Registrarse')
        self.assertContains(entry_resp, 'disabled')

        # 2. Candidate saves personal fields (tampered correo must be ignored)
        save_resp = self.client.post(
            entry_url,
            data={
                'nacionalidad': 'E',
                'cedula': '84567890',
                'nombre': 'maría',
                'apellido': 'gonzález',
                'fecha_nacimiento': '1995-05-10',
                'genero': 'F',
                'correo': 'otro.correo@example.com',
            },
        )
        take_url = reverse('assessments:invitation_take', args=[invitation.id])
        self.assertRedirects(save_resp, take_url)
        invitation.refresh_from_db()
        self.assertEqual(invitation.candidate_nationality, 'E')
        self.assertEqual(invitation.candidate_cedula, 'E84567890')
        self.assertEqual(invitation.candidate_first_name, 'MARÍA')
        self.assertEqual(invitation.candidate_last_name, 'GONZÁLEZ')
        self.assertIsNotNone(invitation.started_at)
        self.assertIsNotNone(invitation.expires_at)

        # 3. Candidate completes the test
        post_data = {'duration_seconds': '200'}
        for q in assessment.questions.prefetch_related('choices'):
            correct = q.choices.get(is_correct=True)
            post_data[f'question_{q.id}'] = str(correct.id)

        mail.outbox.clear()
        submit_resp = self.client.post(take_url, data=post_data, follow=True)
        self.assertEqual(submit_resp.status_code, 200)
        self.assertContains(submit_resp, 'Test finalizado')
        self.assertContains(submit_resp, 'revise su correo')
        self.assertContains(submit_resp, 'Cerrar')

        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.completed_at)
        self.assertIsNotNone(invitation.attempt)
        attempt = invitation.attempt
        self.assertEqual(attempt.patient_snapshot.get('nombre_completo'), 'MARÍA GONZÁLEZ')
        self.assertEqual(attempt.patient_snapshot.get('correo'), 'aspirante@example.com')

        # Email sent to candidate's invited email with PDF link
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['aspirante@example.com'])
        pdf_url = reverse('assessments:attempt_pdf', args=[attempt.id])
        self.assertIn(pdf_url, mail.outbox[0].alternatives[0][0])

        # 4. Inviting enterprise can view result & download PDF
        self.client.logout()
        self.client.force_login(emp_user)
        emp_result = self.client.get(reverse('assessments:attempt_result', args=[attempt.id]))
        self.assertEqual(emp_result.status_code, 200)
        emp_pdf = self.client.get(pdf_url)
        self.assertEqual(emp_pdf.status_code, 200)
        self.assertTrue(emp_pdf.content.startswith(b'%PDF'))

        # 5. Unrelated Personal user is blocked (403)
        other_user = User.objects.create_user(
            username='other_personal',
            email='other@example.com',
            password='Password123!',
            first_name='OTRO',
            last_name='USUARIO',
        )
        PatientProfile.objects.create(
            user=other_user,
            birth_date=datetime.date(1990, 1, 1),
            age=36,
            gender='M',
        )
        self.client.force_login(other_user)
        self.assertEqual(
            self.client.get(reverse('assessments:attempt_result', args=[attempt.id])).status_code,
            403,
        )
        self.assertEqual(self.client.get(pdf_url).status_code, 403)
