# ai_engine/models.py
from django.db import models
from django.utils import timezone
from django.conf import settings
from school.models import School
from school.services import managers
import uuid

# Import GradeLevel from students app
from students.models import GradeLevel


class RiskAssessmentRun(models.Model):
    """One batch computation of dropout-risk scores for every active student."""
    STATUS_CHOICES = (
        ('PENDING', 'Queued'),
        ('RUNNING', 'Assessing'),
        ('COMPLETE', 'Complete'),
        ('FAILED', 'Failed'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='risk_assessment_runs')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.CASCADE,
                                      related_name='risk_assessment_runs')
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    computed_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    error_message = models.CharField(max_length=500, blank=True, null=True)
    students_assessed = models.PositiveIntegerField(default=0)
    high_risk_count = models.PositiveIntegerField(default=0)
    critical_risk_count = models.PositiveIntegerField(default=0)

    objects = managers.TenantManager()

    class Meta:
        ordering = ['-computed_at']

    def __str__(self):
        return f"Risk run {self.computed_at:%Y-%m-%d %H:%M} - {self.academic_term} [{self.get_status_display()}]"


class StudentRiskAssessment(models.Model):
    RISK_BANDS = (
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(RiskAssessmentRun, on_delete=models.CASCADE, related_name='assessments')
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='student_risk_assessments')
    student = models.ForeignKey('students.Student', on_delete=models.CASCADE, related_name='risk_assessments')

    risk_score = models.FloatField(help_text="0-100, higher means higher dropout risk.")
    risk_band = models.CharField(max_length=10, choices=RISK_BANDS)

    attendance_rate = models.FloatField(null=True, blank=True)
    attendance_points = models.FloatField(default=0.0)
    grade_average = models.FloatField(null=True, blank=True)
    grade_trend = models.FloatField(null=True, blank=True)
    grade_points = models.FloatField(default=0.0)
    fee_overdue_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fee_overdue_days = models.PositiveIntegerField(default=0)
    finance_points = models.FloatField(default=0.0)

    contributing_factors = models.JSONField(default=list, blank=True)
    narrative = models.TextField(blank=True, null=True)

    class Meta:
        unique_together = ('run', 'student')
        ordering = ['-risk_score']

    def __str__(self):
        return f"{self.student.user.get_full_name()} - {self.risk_band} ({self.risk_score:.0f})"


class ReportCardBatch(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Queued'),
        ('RUNNING', 'Generating'),
        ('COMPLETE', 'Complete'),
        ('FAILED', 'Failed'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='report_card_batches')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.CASCADE,
                                      related_name='report_card_batches')
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    generated_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    error_message = models.CharField(max_length=500, blank=True, null=True)
    students_processed = models.PositiveIntegerField(default=0)
    students_skipped_finalized = models.PositiveIntegerField(default=0)

    objects = managers.TenantManager()

    class Meta:
        ordering = ['-generated_at']

    def __str__(self):
        return f"Report card batch {self.generated_at:%Y-%m-%d %H:%M} - {self.academic_term} [{self.get_status_display()}]"


class ReportCommentBatch(models.Model):
    """Background batch for AI teacher/headteacher report-card comments."""
    STATUS_CHOICES = (
        ('PENDING', 'Queued'),
        ('RUNNING', 'Generating'),
        ('COMPLETE', 'Complete'),
        ('FAILED', 'Failed'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='report_comment_batches')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.CASCADE, related_name='report_comment_batches')
    school_class = models.ForeignKey('academics.SchoolClass', on_delete=models.SET_NULL, null=True, blank=True, related_name='report_comment_batches')
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='report_comment_batches')
    generated_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    only_missing = models.BooleanField(default=True)
    regenerate_ai = models.BooleanField(default=False)
    generate_teacher = models.BooleanField(default=True)
    generate_headteacher = models.BooleanField(default=True)
    students_processed = models.PositiveIntegerField(default=0)
    teacher_comments_generated = models.PositiveIntegerField(default=0)
    headteacher_comments_generated = models.PositiveIntegerField(default=0)
    students_skipped_finalized = models.PositiveIntegerField(default=0)
    failures = models.PositiveIntegerField(default=0)
    error_message = models.CharField(max_length=500, blank=True, default='')

    objects = managers.TenantManager()

    class Meta:
        ordering = ['-generated_at']

    def __str__(self):
        return f"Report comments {self.generated_at:%Y-%m-%d %H:%M} - {self.academic_term} [{self.get_status_display()}]"


class ReportCard(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='report_cards')
    student = models.ForeignKey('students.Student', on_delete=models.CASCADE, related_name='report_cards')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.CASCADE, related_name='report_cards')
    last_batch = models.ForeignKey(ReportCardBatch, on_delete=models.SET_NULL, null=True, related_name='report_cards')

    overall_average = models.FloatField(null=True, blank=True)
    attendance_rate = models.FloatField(null=True, blank=True)
    subject_breakdown = models.JSONField(default=list, blank=True)

    # Enterprise end-of-term result snapshot. These fields make the report
    # card a complete academic document rather than an AI comment record.
    overall_grade = models.CharField(max_length=10, blank=True, default="")
    overall_remark = models.CharField(max_length=100, blank=True, default="")
    total_marks = models.FloatField(default=0)
    total_possible = models.FloatField(default=0)
    overall_position = models.PositiveIntegerField(null=True, blank=True)
    class_size = models.PositiveIntegerField(default=0)
    attendance_present = models.PositiveIntegerField(default=0)
    attendance_absent = models.PositiveIntegerField(default=0)
    attendance_late = models.PositiveIntegerField(default=0)
    attendance_total = models.PositiveIntegerField(default=0)
    ca_weight = models.FloatField(default=30)
    exam_weight = models.FloatField(default=70)
    conduct = models.CharField(max_length=100, blank=True, default="")
    teacher_comment = models.TextField(blank=True, default="")
    headteacher_comment = models.TextField(blank=True, default="")
    promotion_status = models.CharField(max_length=30, blank=True, default="")
    next_term_date = models.DateField(null=True, blank=True)

    COMMENT_SOURCE_CHOICES = (
        ('BLANK', 'Blank'),
        ('AI', 'AI Generated'),
        ('MANUAL', 'Manually Edited'),
    )
    teacher_comment_source = models.CharField(max_length=10, choices=COMMENT_SOURCE_CHOICES, default='BLANK')
    headteacher_comment_source = models.CharField(max_length=10, choices=COMMENT_SOURCE_CHOICES, default='BLANK')
    teacher_comment_generated_at = models.DateTimeField(null=True, blank=True)
    headteacher_comment_generated_at = models.DateTimeField(null=True, blank=True)
    teacher_comment_edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='edited_teacher_report_comments')
    teacher_comment_edited_at = models.DateTimeField(null=True, blank=True)
    headteacher_comment_edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='edited_headteacher_report_comments')
    headteacher_comment_edited_at = models.DateTimeField(null=True, blank=True)

    # Official signature snapshots. Live staff signatures are used for draft
    # exports; once a card is finalized these snapshots preserve the exact
    # signatures and names that were approved for that academic record.
    teacher_signature_snapshot = models.ImageField(
        upload_to='report_card_signatures/%Y/%m/',
        null=True,
        blank=True,
    )
    teacher_signature_name = models.CharField(max_length=255, blank=True, default='')
    headteacher_signature_snapshot = models.ImageField(
        upload_to='report_card_signatures/%Y/%m/',
        null=True,
        blank=True,
    )
    headteacher_signature_name = models.CharField(max_length=255, blank=True, default='')

    ai_narrative = models.TextField(blank=True, default="")
    ai_last_generated_at = models.DateTimeField(null=True, blank=True)
    edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='edited_report_cards')
    edited_at = models.DateTimeField(null=True, blank=True)

    is_finalized = models.BooleanField(default=False)
    finalized_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='finalized_report_cards')
    finalized_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = managers.TenantManager()

    class Meta:
        unique_together = ('student', 'academic_term')
        ordering = ['student__user__first_name']

    def __str__(self):
        status = "Finalized" if self.is_finalized else "Draft"
        return f"{self.student.user.get_full_name()} - {self.academic_term} [{status}]"


class ReportCardReleaseBatch(models.Model):
    STATUS_CHOICES = (
        ('PENDING', 'Queued'), ('RUNNING', 'Processing'), ('COMPLETE', 'Complete'),
        ('PARTIAL', 'Partial - some cards blocked'), ('FAILED', 'Failed'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='report_card_release_batches')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.CASCADE, related_name='report_card_release_batches')
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='PENDING')
    auto_finalize = models.BooleanField(default=True)
    email_parents = models.BooleanField(default=True)
    generate_print_pack = models.BooleanField(default=True)
    generated_count = models.PositiveIntegerField(default=0)
    finalized_count = models.PositiveIntegerField(default=0)
    blocked_count = models.PositiveIntegerField(default=0)
    emailed_count = models.PositiveIntegerField(default=0)
    email_failed_count = models.PositiveIntegerField(default=0)
    email_skipped_count = models.PositiveIntegerField(default=0)
    print_pack_count = models.PositiveIntegerField(default=0)
    print_pack = models.FileField(upload_to='report_card_print_packs/%Y/%m/', blank=True, null=True)
    print_pack_generated_at = models.DateTimeField(null=True, blank=True)
    blocked_details = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True, default='')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = managers.TenantManager()

    class Meta:
        ordering = ['-created_at']


class EmailHealthCheck(models.Model):
    """Persistent SMTP health-test history for each school."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='email_health_checks')
    tested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    recipient_email = models.EmailField(blank=True, default='')
    success = models.BooleanField(default=False)
    connection_verified = models.BooleanField(default=False)
    message = models.TextField(blank=True, default='')
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    objects = managers.TenantManager()

    class Meta:
        ordering = ['-created_at']


class ReportCardDelivery(models.Model):
    STATUS_CHOICES = (('PENDING', 'Pending'), ('SENT', 'Sent'), ('FAILED', 'Failed'), ('SKIPPED', 'Skipped'))
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    release_batch = models.ForeignKey(ReportCardReleaseBatch, on_delete=models.CASCADE, related_name='deliveries')
    report_card = models.ForeignKey('ReportCard', on_delete=models.CASCADE, related_name='deliveries')
    recipient_email = models.EmailField(blank=True, default='')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    sent_at = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    retry_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['release_batch', 'report_card'], name='unique_release_report_card_delivery')]
        indexes = [
            models.Index(fields=['status', 'next_retry_at'], name='rcdelivery_retry_idx'),
            models.Index(fields=['release_batch', 'status'], name='rcdelivery_batch_status_idx'),
        ]


class PaymentReminder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='payment_reminders')
    invoice = models.ForeignKey('finance.Invoice', on_delete=models.CASCADE, related_name='reminders')
    student = models.ForeignKey('students.Student', on_delete=models.CASCADE, related_name='payment_reminders')

    message = models.TextField()
    generated_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                     related_name='drafted_reminders')
    edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='edited_reminders')
    edited_at = models.DateTimeField(null=True, blank=True)

    is_sent = models.BooleanField(default=False)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='sent_reminders')
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-generated_at']

    def __str__(self):
        sent = "Sent" if self.is_sent else "Draft"
        return f"Reminder for {self.student.user.get_full_name()} - {self.invoice} [{sent}]"


class ParentChatMessage(models.Model):
    SENDER_CHOICES = (('PARENT', 'Parent'), ('ASSISTANT', 'Assistant'))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='parent_chat_messages')
    parent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='parent_chat_messages',
                               limit_choices_to={'role': 'PARENT'})
    student = models.ForeignKey('students.Student', on_delete=models.CASCADE, related_name='parent_chat_messages')
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender}: {self.content[:50]}"


class GeneratedExam(models.Model):
    """One AI-generated question set with GES curriculum alignment."""
    DIFFICULTY_CHOICES = (
        ('EASY', 'Easy'),
        ('MEDIUM', 'Medium'),
        ('HARD', 'Hard'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='generated_exams')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    title = models.CharField(max_length=200, help_text="e.g., Mid-Term Mathematics Quiz")
    subject = models.CharField(max_length=100)

    subject_ref = models.ForeignKey(
        'academics.Subject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_exams'
    )

    topic = models.CharField(max_length=200, blank=True)

    school_class = models.ForeignKey(
        'academics.SchoolClass',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_exams'
    )

    # GES Curriculum Stage - uses GradeLevel.STAGE_CHOICES
    ges_stage = models.CharField(
        max_length=10,
        choices=GradeLevel.STAGE_CHOICES,
        default='OTHER',
        help_text="GES curriculum stage used for generating this exam"
    )

    grade_level = models.CharField(max_length=50, blank=True, help_text="Display name of the grade level")
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='MEDIUM')

    linked_assessment = models.ForeignKey(
        'assessments.Assessment', on_delete=models.SET_NULL, null=True, blank=True, related_name='generated_exam'
    )

    objects = managers.TenantManager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.subject}, {self.get_difficulty_display()})"


class GeneratedQuestion(models.Model):
    TYPE_CHOICES = (
        ('MCQ', 'Multiple Choice'),
        ('TRUE_FALSE', 'True / False'),
        ('SHORT_ANSWER', 'Short Answer'),
        ('ESSAY', 'Essay'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exam = models.ForeignKey(GeneratedExam, on_delete=models.CASCADE, related_name='questions')
    order = models.PositiveIntegerField(default=0)
    question_type = models.CharField(max_length=15, choices=TYPE_CHOICES)
    question_text = models.TextField()
    options = models.JSONField(default=list, blank=True)
    correct_answer = models.TextField()
    points = models.PositiveIntegerField(default=1)

    is_ai_generated = models.BooleanField(default=True)
    edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='edited_questions')
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"Q{self.order + 1}: {self.question_text[:60]}"


class AIConversation(models.Model):
    # Every other model in this file uses a UUID primary key, and
    # ai_engine/urls.py routes conversation load/delete through
    # <uuid:conversation_id>. Without this field Django falls back to a
    # plain auto-incrementing integer id (1, 2, 3, ...), which can never
    # match a <uuid:...> URL pattern - every "load previous conversation"
    # and "delete conversation" request 404s before it even reaches the
    # view. This was the actual cause of those two features being broken.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_archived = models.BooleanField(default=False)


class AIMessage(models.Model):
    # Individual messages are addressed/returned by id in the Copilot API
    # response payloads and get_conversation_messages formatting - kept as
    # a UUID primary key (matching AIConversation above and every other
    # model in this file) rather than a guessable auto-incrementing int.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ROLE = (("USER", "User"), ("AI", "AI"), ("SYSTEM", "System"))
    conversation = models.ForeignKey(AIConversation, related_name="messages", on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE)
    content = models.TextField()
    execution_time = models.FloatField(default=0)
    model_name = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class AITask(models.Model):
    STATUS = (("PENDING", "Pending"), ("RUNNING", "Running"), ("SUCCESS", "Success"), ("FAILED", "Failed"))
    school = models.ForeignKey(School, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    engine = models.CharField(max_length=80)
    prompt = models.TextField()
    response = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)


class AIActivity(models.Model):
    TYPE_CHOICES = [
        ("RISK", "Risk Assessment"),
        ("REPORT_CARD", "Report Card"),
        ("FINANCE", "Finance"),
        ("PAYMENT_REMINDER", "Payment Reminder"),
        ("EXAM", "Exam Generator"),
        ("PARENT_CHAT", "Parent Assistant"),
        ("TIMETABLE", "Timetable"),
        ("LESSON_PLAN", "Lesson Plan"),
        ("GENERAL", "General"),
    ]
    STATUS_CHOICES = [("SUCCESS", "Success"), ("WARNING", "Warning"), ("FAILED", "Failed")]

    school = models.ForeignKey("school.School", on_delete=models.CASCADE, related_name="ai_activities")
    activity_type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="SUCCESS")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class AIRequest(models.Model):
    ENGINE_CHOICES = (
    ("RISK", "Risk"), ("REPORT", "Report Card"), ("FINANCE", "Finance"), ("EXAM", "Exam"), ("PARENT", "Parent"),
    ("GENERAL", "General"))
    STATUS = (("SUCCESS", "Success"), ("FAILED", "Failed"), ("RUNNING", "Running"))

    school = models.ForeignKey(School, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    engine = models.CharField(max_length=30, choices=ENGINE_CHOICES)
    prompt = models.TextField()
    response = models.TextField(blank=True)
    model_name = models.CharField(max_length=80, blank=True)
    execution_time = models.FloatField(default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="RUNNING")
    created_at = models.DateTimeField(auto_now_add=True)


class AIConfiguration(models.Model):
    school = models.OneToOneField(School, on_delete=models.CASCADE)
    provider = models.CharField(max_length=30, default="Groq")
    model_name = models.CharField(max_length=100, default="llama-3.3-70b-versatile")
    temperature = models.FloatField(default=0.3)
    max_tokens = models.IntegerField(default=2048)
    enable_exam_ai = models.BooleanField(default=True)
    enable_finance_ai = models.BooleanField(default=True)
    enable_risk_ai = models.BooleanField(default=True)
    enable_parent_ai = models.BooleanField(default=True)
    enable_report_ai = models.BooleanField(default=True)


class SubstituteAssignment(models.Model):
    STATUS_CHOICES = (('SUGGESTED', 'Suggested'), ('CONFIRMED', 'Confirmed'), ('UNCOVERED', 'No substitute available'))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='substitute_assignments')
    absence = models.ForeignKey('staff.TeacherAbsence', on_delete=models.CASCADE, related_name='substitute_assignments')
    timetable_entry = models.ForeignKey('academics.TimetableEntry', on_delete=models.CASCADE,
                                        related_name='substitute_assignments')

    suggested_substitute = models.ForeignKey('staff.Teacher', on_delete=models.SET_NULL, null=True, blank=True,
                                             related_name='+')
    confirmed_substitute = models.ForeignKey('staff.Teacher', on_delete=models.SET_NULL, null=True, blank=True,
                                             related_name='substitute_cover_assignments')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='SUGGESTED')

    handover_note = models.TextField(blank=True)
    note_edited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='+')
    note_edited_at = models.DateTimeField(null=True, blank=True)

    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='+')
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('absence', 'timetable_entry')
        ordering = ['timetable_entry__timeslot__period_index']

    def __str__(self):
        return f"Cover for {self.timetable_entry} ({self.get_status_display()})"


class AIInsight(models.Model):
    LEVELS = (("INFO", "Info"), ("SUCCESS", "Success"), ("WARNING", "Warning"), ("CRITICAL", "Critical"))

    school = models.ForeignKey("school.School", on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    message = models.TextField()
    level = models.CharField(max_length=20, choices=LEVELS, default="INFO")
    source = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]


class AIAutomationTask(models.Model):
    # ai_engine/urls.py routes task approval through <uuid:task_id> (see
    # approve_task in views/automation.py), so this needs a real UUID
    # primary key for the same reason AIConversation/AIMessage do above -
    # without it every "approve" request 404s before reaching the view.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    STATUS_CHOICES = (
    ("PENDING", "Pending"), ("APPROVED", "Approved"), ("RUNNING", "Running"), ("COMPLETED", "Completed"),
    ("FAILED", "Failed"), ("CANCELLED", "Cancelled"))
    PRIORITY_CHOICES = (("LOW", "Low"), ("MEDIUM", "Medium"), ("HIGH", "High"), ("CRITICAL", "Critical"))

    school = models.ForeignKey("school.School", on_delete=models.CASCADE, related_name="automation_tasks")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    task_type = models.CharField(max_length=100)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="MEDIUM")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    metadata = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="created_ai_tasks")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="approved_ai_tasks")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["school", "status"]), models.Index(fields=["task_type"]),
                   models.Index(fields=["priority"])]

    def __str__(self):
        return self.title


# ============================================================================
# STEP 1 — AI TOOL REGISTRY: SECURE EXECUTION AUDIT LOG
# ============================================================================

class ToolExecutionLog(models.Model):
    """
    Audit trail for every AI tool invocation that goes through the
    secure ToolRegistry executor (ai_engine.services.tool_registry).

    This is distinct from AIActivity (human-readable activity feed) and
    AIRequest (chat-level request/response log): this table records the
    low-level tool call itself — what tool, with what arguments, whether
    it was authorized, how long it took, and whether it succeeded — so
    that tool execution can be audited independently of the higher-level
    conversation.
    """
    STATUS_CHOICES = (
        ("SUCCESS", "Success"),
        ("DENIED", "Permission Denied"),
        ("INVALID", "Invalid Arguments"),
        ("TIMEOUT", "Timed Out"),
        ("ERROR", "Error"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey("school.School", on_delete=models.CASCADE,
                                related_name="tool_execution_logs", null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                              null=True, blank=True, related_name="tool_execution_logs")
    tool_name = models.CharField(max_length=100, db_index=True)
    required_capability = models.CharField(max_length=100, blank=True)
    arguments = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="SUCCESS")
    result_summary = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["school", "tool_name"]),
            models.Index(fields=["school", "status"]),
        ]

    def __str__(self):
        return f"{self.tool_name} [{self.status}] {self.created_at:%Y-%m-%d %H:%M}"


# ============================================================================
# STEP 2 — SCHOOL AI MEMORY
# ============================================================================

class SchoolAIMemory(models.Model):
    """
    Persistent memory the AI copilot can draw on across conversations.

    Two scopes:
      - SCHOOL: shared facts/preferences about how the school operates
        (e.g. "Term 2 always starts the first Monday of May",
        "Reports go out through the Registrar, not Bursar").
      - USER: facts specific to one staff member's working style
        (e.g. "Mr. Mensah prefers report narratives in a formal tone").

    Memories are plain facts recorded by the system or confirmed by a
    user — never silently inferred and injected without being stored
    through remember(). Expired or deactivated memories are excluded
    from recall automatically.
    """
    SCOPE_CHOICES = (
        ("SCHOOL", "School-wide"),
        ("USER", "User-specific"),
    )
    MEMORY_TYPE_CHOICES = (
        ("FACT", "Fact"),
        ("PREFERENCE", "Preference"),
        ("DECISION", "Decision"),
        ("POLICY", "School Policy"),
        ("CONTEXT", "Situational Context"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey("school.School", on_delete=models.CASCADE,
                                related_name="ai_memories")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              null=True, blank=True, related_name="ai_memories")
    scope = models.CharField(max_length=10, choices=SCOPE_CHOICES, default="SCHOOL")
    memory_type = models.CharField(max_length=20, choices=MEMORY_TYPE_CHOICES, default="FACT")
    key = models.CharField(max_length=150, blank=True,
                            help_text="Short stable label, e.g. 'term_start_policy'. "
                                      "Used to find/update the same memory instead of duplicating it.")
    content = models.TextField()
    importance = models.PositiveSmallIntegerField(default=2,
                                                    help_text="1=low, 2=normal, 3=high — higher ranks first in recall.")
    source = models.CharField(max_length=100, blank=True,
                               help_text="Where this memory came from, e.g. 'chat', 'briefing', 'admin'.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="+")
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-importance", "-updated_at"]
        indexes = [
            models.Index(fields=["school", "scope", "is_active"]),
            models.Index(fields=["school", "user", "is_active"]),
            models.Index(fields=["school", "key"]),
        ]

    def __str__(self):
        return f"[{self.scope}] {self.key or self.content[:40]}"


# ============================================================================
# STEP 3 — GHANA EDUCATION RAG / KNOWLEDGE BASE
# ============================================================================

class GhanaEducationKnowledgeDocument(models.Model):
    """
    Curated, locally-stored Ghana education knowledge — the actual
    content the RAG layer searches over, as opposed to
    ghana_education.GHANA_EDUCATION_DOMAINS (which is just a topic
    taxonomy used for routing, with no retrievable content of its own).

    Deliberately NOT tenant-scoped: general Ghana education knowledge
    (GES/NaCCA/MoE/WAEC structure and policy) is the same for every
    school on the platform, so one curated library serves all of them.
    School-specific facts belong in SchoolAIMemory instead.

    Every document must be traceable to an official source (source_name
    + source_url) so the citation engine (Step 4) always has something
    genuine to cite — this table is the thing that makes citations
    possible instead of the AI inventing them.
    """
    SOURCE_CHOICES = (
        ("GES", "Ghana Education Service"),
        ("NACCA", "National Council for Curriculum and Assessment"),
        ("MOE", "Ministry of Education"),
        ("WAEC", "West African Examinations Council"),
        ("OTHER", "Other Official Source"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    domain = models.CharField(max_length=80, db_index=True,
                               help_text="Matches a key in ghana_education.GHANA_EDUCATION_DOMAINS, "
                                         "e.g. 'nacca', 'bece', 'shs'.")
    title = models.CharField(max_length=255)
    source_name = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="OTHER")
    source_url = models.URLField()
    content = models.TextField(help_text="Curated excerpt/summary in plain language, not a verbatim "
                                          "copy of copyrighted material.")
    effective_date = models.DateField(null=True, blank=True,
                                       help_text="When this fact/policy took effect, if known.")
    last_verified_at = models.DateField(null=True, blank=True,
                                         help_text="Last time a human confirmed this is still accurate.")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["domain", "title"]
        indexes = [
            models.Index(fields=["domain", "is_active"]),
            models.Index(fields=["source_name"]),
        ]

    def __str__(self):
        return f"[{self.source_name}] {self.title}"

class AcademicInterventionPlan(models.Model):
    """A school-owned, measurable support plan for an individual student."""
    STATUS_CHOICES = (
        ('ACTIVE', 'Active'),
        ('ON_HOLD', 'On hold'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    )
    PRIORITY_CHOICES = (
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
        ('CRITICAL', 'Critical'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='academic_intervention_plans')
    student = models.ForeignKey('students.Student', on_delete=models.CASCADE, related_name='academic_intervention_plans')
    academic_term = models.ForeignKey('school.AcademicTerm', on_delete=models.SET_NULL, null=True, blank=True, related_name='intervention_plans')
    # The intervention term is the follow-up period; baseline_term records the
    # earlier completed term used for an objective before/after comparison.
    baseline_term = models.ForeignKey('school.AcademicTerm', on_delete=models.SET_NULL, null=True, blank=True, related_name='baseline_intervention_plans')
    subject = models.CharField(max_length=150, blank=True, default='')
    title = models.CharField(max_length=180)
    concern = models.TextField()
    baseline = models.CharField(max_length=240, blank=True, default='')
    goal = models.TextField()
    strategies = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='MEDIUM')
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='ACTIVE')
    start_date = models.DateField(default=timezone.now)
    review_date = models.DateField(null=True, blank=True)
    outcome = models.TextField(blank=True, default='')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_academic_interventions')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='created_academic_interventions')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = managers.TenantManager()

    class Meta:
        ordering = ['-updated_at', '-created_at']
        indexes = [
            models.Index(fields=['school', 'status'], name='acad_interv_school_status'),
            models.Index(fields=['student', 'status'], name='acad_interv_student_status'),
            models.Index(fields=['review_date', 'status'], name='acad_interv_review_status'),
        ]

    def __str__(self):
        return '{} - {}'.format(self.student, self.title)


class InterventionProgressEntry(models.Model):
    """Dated evidence of support delivered and student progress observed."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(AcademicInterventionPlan, on_delete=models.CASCADE, related_name='progress_entries')
    session_date = models.DateField(default=timezone.now)
    activity = models.CharField(max_length=180)
    observation = models.TextField()
    next_step = models.TextField(blank=True, default='')
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='intervention_progress_entries')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-session_date', '-created_at']

    def __str__(self):
        return '{} - {}'.format(self.plan.title, self.session_date)


class SchoolManagementAction(models.Model):
    """A school-scoped, auditable management action approved for follow-up."""

    DOMAIN_CHOICES = (
        ("attendance", "Attendance"),
        ("academics", "Academics"),
        ("finance", "Finance"),
        ("staff", "Staff"),
        ("operations", "Operations"),
        ("general", "General"),
    )
    PRIORITY_CHOICES = (
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("CRITICAL", "Critical"),
    )
    STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("IN_PROGRESS", "In Progress"),
        ("BLOCKED", "Blocked"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    )
    ORIGIN_CHOICES = (
        ("MANUAL", "Manually created"),
        ("COPILOT_REVIEWED", "Reviewed Copilot recommendation"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="management_actions"
    )
    domain = models.CharField(max_length=20, choices=DOMAIN_CHOICES, default="general")
    title = models.CharField(max_length=220)
    description = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="PENDING")
    origin = models.CharField(max_length=20, choices=ORIGIN_CHOICES, default="MANUAL")
    evidence_summary = models.TextField(blank=True, default="")
    source_reference = models.CharField(max_length=255, blank=True, default="")
    success_measure = models.TextField(blank=True, default="")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="assigned_school_management_actions",
    )
    due_date = models.DateField(null=True, blank=True)
    review_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_school_management_actions",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="updated_school_management_actions",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = managers.TenantManager()

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("school", "status"), name="sma_school_status_idx"),
            models.Index(fields=("school", "domain"), name="sma_school_domain_idx"),
            models.Index(fields=("assigned_to", "status"), name="sma_assignee_status_idx"),
            models.Index(fields=("due_date", "status"), name="sma_due_status_idx"),
        ]

    def __str__(self):
        return self.title


class SchoolManagementActionUpdate(models.Model):
    """Append-only progress and change history for a management action."""

    EVENT_CHOICES = (
        ("CREATED", "Action created"),
        ("PROGRESS", "Progress update"),
        ("STATUS", "Status changed"),
        ("ASSIGNMENT", "Assignment changed"),
        ("SCHEDULE", "Schedule changed"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    action = models.ForeignKey(
        SchoolManagementAction, on_delete=models.CASCADE, related_name="updates"
    )
    event_type = models.CharField(max_length=12, choices=EVENT_CHOICES, default="PROGRESS")
    note = models.TextField()
    previous_status = models.CharField(max_length=12, blank=True, default="")
    new_status = models.CharField(max_length=12, blank=True, default="")
    evidence_reference = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="school_management_action_updates",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("action", "-created_at"), name="sma_update_action_dt_idx"),
        ]

    def __str__(self):
        return "{} - {}".format(self.action.title, self.get_event_type_display())


class ScheduledSchoolReport(models.Model):
    """A school-scoped weekly or monthly executive report email schedule."""

    CADENCE_CHOICES = (
        ("WEEKLY", "Weekly"),
        ("MONTHLY", "Monthly"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="scheduled_management_reports"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="scheduled_school_reports",
    )
    cadence = models.CharField(max_length=10, choices=CADENCE_CHOICES)
    weekday = models.PositiveSmallIntegerField(default=0)
    month_day = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    next_run_at = models.DateTimeField()
    last_run_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = managers.TenantManager()

    class Meta:
        ordering = ("next_run_at",)
        indexes = [
            models.Index(fields=("is_active", "next_run_at"), name="smr_schedule_due_idx"),
            models.Index(fields=("school", "is_active"), name="smr_schedule_school_idx"),
        ]

    @property
    def weekday_label(self):
        return ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[self.weekday]

    def __str__(self):
        return "{} school report ({})".format(self.get_cadence_display(), self.school)


class SchoolManagementReportRun(models.Model):
    """Auditable result of a scheduled executive report delivery."""

    STATUS_CHOICES = (
        ("SUCCESS", "Sent"),
        ("FAILED", "Failed"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="management_report_runs"
    )
    schedule = models.ForeignKey(
        ScheduledSchoolReport, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="runs",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="school_management_report_runs",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="FAILED")
    report_period_start = models.DateField()
    report_period_end = models.DateField()
    report_data = models.JSONField(default=dict, blank=True)
    sent_to = models.EmailField(blank=True, default="")
    error_message = models.CharField(max_length=500, blank=True, default="")
    generated_at = models.DateTimeField(auto_now_add=True)

    objects = managers.TenantManager()

    class Meta:
        ordering = ("-generated_at",)
        indexes = [
            models.Index(fields=("school", "-generated_at"), name="smr_run_school_dt_idx"),
            models.Index(fields=("schedule", "-generated_at"), name="smr_run_schedule_dt_idx"),
        ]

    def __str__(self):
        return "Management report {} ({})".format(self.generated_at, self.status)


class SchoolImprovementPlan(models.Model):
    """A school-approved, measurable improvement objective linked to an action."""

    DOMAIN_CHOICES = (
        ("attendance", "Attendance"),
        ("academics", "Academics"),
        ("finance", "Finance"),
        ("staff", "Staff"),
        ("operations", "Operations"),
        ("general", "General"),
    )
    PRIORITY_CHOICES = (
        ("LOW", "Low"),
        ("MEDIUM", "Medium"),
        ("HIGH", "High"),
        ("CRITICAL", "Critical"),
    )
    STATUS_CHOICES = (
        ("DRAFT", "Draft"),
        ("APPROVED", "Approved"),
        ("IN_PROGRESS", "In progress"),
        ("ON_HOLD", "On hold"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="improvement_plans"
    )
    domain = models.CharField(max_length=20, choices=DOMAIN_CHOICES, default="general")
    title = models.CharField(max_length=220)
    problem_statement = models.TextField()
    objective = models.TextField()
    evidence_summary = models.TextField(blank=True, default="")
    source_reference = models.CharField(max_length=255, blank=True, default="")
    baseline_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    target_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    current_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    measurement_unit = models.CharField(max_length=30, blank=True, default="%")
    success_measure = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="DRAFT")
    progress_percent = models.PositiveSmallIntegerField(default=0)
    start_date = models.DateField(default=timezone.now)
    target_date = models.DateField(null=True, blank=True)
    review_date = models.DateField(null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="owned_school_improvement_plans",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_school_improvement_plans",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_school_improvement_plans",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    management_action = models.OneToOneField(
        "ai_engine.SchoolManagementAction", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="improvement_plan",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = managers.TenantManager()

    class Meta:
        ordering = ("-updated_at", "-created_at")
        indexes = [
            models.Index(fields=("school", "status"), name="sip_school_status_idx"),
            models.Index(fields=("school", "domain"), name="sip_school_domain_idx"),
            models.Index(fields=("owner", "status"), name="sip_owner_status_idx"),
            models.Index(fields=("target_date", "status"), name="sip_target_status_idx"),
        ]

    def __str__(self):
        return self.title


class SchoolImprovementProgress(models.Model):
    """Append-only evidence log for an approved school improvement plan."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        SchoolImprovementPlan, on_delete=models.CASCADE, related_name="progress_entries"
    )
    progress_percent = models.PositiveSmallIntegerField()
    current_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    update_note = models.TextField()
    evidence_reference = models.CharField(max_length=500, blank=True, default="")
    next_step = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="school_improvement_progress_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("plan", "-created_at"), name="sip_progress_plan_dt_idx"),
        ]

    def __str__(self):
        return "{} - {}%".format(self.plan.title, self.progress_percent)


class SchoolImprovementMilestone(models.Model):
    """A dated, auditable execution milestone belonging to an improvement plan."""

    STATUS_CHOICES = (
        ("PENDING", "Pending"),
        ("IN_PROGRESS", "In progress"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(
        SchoolImprovementPlan, on_delete=models.CASCADE, related_name="milestones"
    )
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="PENDING")
    completion_note = models.TextField(blank=True, default="")
    evidence_reference = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_school_improvement_milestones",
    )
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="completed_school_improvement_milestones",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("due_date", "created_at")
        indexes = [
            models.Index(fields=("plan", "status"), name="sip_mile_plan_status_idx"),
            models.Index(fields=("due_date", "status"), name="sip_mile_due_status_idx"),
        ]

    def __str__(self):
        return "{} - {}".format(self.plan.title, self.title)
