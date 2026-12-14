from django.contrib import admin

from .models import Answer, Assessment, AssessmentInvitation, Choice, Dimension, EmailVerificationCode, EnterpriseProfile, PatientProfile, Question, TestAttempt


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'slug', 'test_type', 'estimated_minutes', 'is_active', 'order')
    list_filter = ('test_type', 'is_active')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(Dimension)
class DimensionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'assessment', 'order')
    list_filter = ('assessment',)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('order', 'assessment', 'dimension', 'question_type', 'is_reversed', 'short_text')
    list_filter = ('assessment', 'question_type', 'dimension')
    inlines = [ChoiceInline]

    @admin.display(description='Pregunta')
    def short_text(self, obj: Question) -> str:
        return obj.text[:70]


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('cedula', 'get_full_name', 'get_email', 'phone_number', 'age', 'gender', 'nationality', 'created_at')
    search_fields = ('cedula', 'phone_number', 'user__first_name', 'user__last_name', 'user__email')
    list_filter = ('gender', 'nationality')

    @admin.display(description='Nombre completo')
    def get_full_name(self, obj: PatientProfile) -> str:
        return obj.user.get_full_name().upper()

    @admin.display(description='Correo')
    def get_email(self, obj: PatientProfile) -> str:
        return obj.user.email


@admin.register(EnterpriseProfile)
class EnterpriseProfileAdmin(admin.ModelAdmin):
    list_display = ('rif', 'business_name', 'entity_type', 'get_email', 'created_at')
    search_fields = ('rif', 'business_name', 'user__email')
    list_filter = ('entity_type',)

    @admin.display(description='Correo')
    def get_email(self, obj: EnterpriseProfile) -> str:
        return obj.user.email


@admin.register(EmailVerificationCode)
class EmailVerificationCodeAdmin(admin.ModelAdmin):
    list_display = ('email', 'code', 'is_used', 'expires_at', 'created_at')
    search_fields = ('email', 'code')
    list_filter = ('is_used',)


@admin.register(TestAttempt)
class TestAttemptAdmin(admin.ModelAdmin):
    list_display = ('id', 'assessment', 'user', 'guest_name', 'summary_score', 'summary_code', 'completed_at')
    list_filter = ('assessment',)
    readonly_fields = ('id', 'started_at', 'results_payload')


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'likert_value', 'selected_choice', 'is_correct')


@admin.register(AssessmentInvitation)
class AssessmentInvitationAdmin(admin.ModelAdmin):
    list_display = ('id', 'enterprise', 'assessment', 'invited_email', 'time_limit_minutes', 'status', 'created_at', 'completed_at')
    list_filter = ('assessment', 'time_limit_minutes')
    search_fields = ('invited_email', 'candidate_email', 'candidate_first_name', 'candidate_last_name', 'enterprise__business_name')
    readonly_fields = ('id', 'created_at', 'started_at', 'expires_at', 'completed_at')
