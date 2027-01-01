# ai_engine/urls.py
from django.urls import path
from . import views
from ai_engine.views.command_center import StudentInterventionView, intervention_center
from ai_engine.views.academic_dashboard import academic_performance_dashboard
from ai_engine.views.academic_reports import (
    academic_performance_reports, export_academic_performance_csv,
    export_academic_performance_print,
)
from ai_engine.views.interventions import (
    intervention_plans, create_intervention_plan, intervention_plan_detail,
    add_intervention_progress, update_intervention_status,
)
from ai_engine.views.ghana_education import (
    ghana_education_home,
    ghana_education_topic_detail,
    ghana_education_search,
    ghana_education_ask_copilot,
)
from ai_engine.views.exams import exam_subject_options
from ai_engine.views.exports import (
    export_exam,
    export_report_card,
    export_risk_assessment,
    export_finance_insights,
)

app_name = 'ai_engine'

urlpatterns = [
    # ============================================================
    # GHANA EDUCATION ROUTES
    # ============================================================
    path('ghana-education/', ghana_education_home, name='ghana_education_home'),
    path('ghana-education/topic/<slug:slug>/', ghana_education_topic_detail, name='ghana_education_topic_detail'),
    path('ghana-education/search/', ghana_education_search, name='ghana_education_search'),
    path('ghana-education/ask-copilot/', ghana_education_ask_copilot, name='ghana_education_ask_copilot'),

    # ============================================================
    # AI COPILOT ROUTES
    # ============================================================
    path('copilot/', views.ai_copilot_page, name='ai_copilot'),
    path('copilot/api/', views.ai_copilot_api, name='ai_copilot_api'),
    path('translator/', views.language_translator, name='language_translator'),
    path('translator/api/', views.language_translator_api, name='language_translator_api'),
    path('copilot/api/conversation/<uuid:conversation_id>/messages/', views.get_conversation_messages, name='get_conversation_messages'),
    path('copilot/api/conversation/<uuid:conversation_id>/delete/', views.delete_conversation, name='delete_conversation'),

    # ============================================================
    # API Endpoints
    # ============================================================
    path('generate-feedback/', views.api_generate_feedback, name='api_generate_feedback'),

    # Risk Assessment
    path('risk-dashboard/', views.risk_dashboard, name='risk_dashboard'),
    path('risk-dashboard/run/', views.trigger_risk_assessment, name='trigger_risk_assessment'),
    path('risk-dashboard/student/<uuid:assessment_id>/', views.student_risk_detail, name='student_risk_detail'),

    # Report Cards
    path('report-cards/', views.report_card_dashboard, name='report_card_dashboard'),
    path('report-cards/run/', views.trigger_report_card_batch, name='trigger_report_card_batch'),
    path('report-cards/generate-all-zip/', views.generate_all_report_cards_zip, name='generate_all_report_cards_zip'),
    path('report-cards/release-all/', views.release_all_report_cards, name='release_all_report_cards'),
    path('report-cards/email-health/', views.email_health_dashboard, name='email_health_dashboard'),
    path('report-cards/email-health/test/', views.run_email_health_test, name='run_email_health_test'),
    path('report-cards/email-delivery/<uuid:delivery_id>/retry/', views.retry_report_card_delivery, name='retry_report_card_delivery'),
    path('report-cards/comments/run/', views.trigger_report_comment_batch, name='trigger_report_comment_batch'),
    path('report-cards/<uuid:report_card_id>/', views.report_card_detail, name='report_card_detail'),
    path('report-cards/<uuid:report_card_id>/save/', views.save_report_card_narrative, name='save_report_card_narrative'),
    path('report-cards/<uuid:report_card_id>/regenerate/', views.regenerate_report_card_narrative, name='regenerate_report_card_narrative'),
    path('report-cards/<uuid:report_card_id>/comments/<str:comment_type>/generate/', views.generate_report_card_comment, name='generate_report_card_comment'),
    path('report-cards/<uuid:report_card_id>/finalize/', views.finalize_report_card, name='finalize_report_card'),
    path('report-cards/<uuid:report_card_id>/unfinalize/', views.unfinalize_report_card, name='unfinalize_report_card'),

    # Finance Insights
    path('finance-insights/', views.finance_insights_dashboard, name='finance_insights_dashboard'),
    path('finance-insights/invoice/<uuid:invoice_id>/', views.invoice_risk_detail, name='invoice_risk_detail'),
    path('finance-insights/invoice/<uuid:invoice_id>/remind/', views.generate_reminder, name='generate_reminder'),
    path('finance-insights/reminder/<uuid:reminder_id>/save/', views.save_reminder, name='save_reminder'),
    path('finance-insights/reminder/<uuid:reminder_id>/sent/', views.mark_reminder_sent, name='mark_reminder_sent'),

    # Exams
    path('exams/', views.exam_dashboard, name='exam_dashboard'),
    path('exams/subject-options/', exam_subject_options, name='exam_subject_options'),
    path('exams/create/', views.create_exam, name='create_exam'),
    path('exams/<uuid:exam_id>/', views.exam_detail, name='exam_detail'),
    path('exams/<uuid:exam_id>/unlink-assessment/', views.unlink_exam_from_assessment, name='unlink_exam_from_assessment'),
    path('exams/<uuid:exam_id>/questions/add/', views.add_exam_question, name='add_exam_question'),
    path('exams/<uuid:exam_id>/questions/<uuid:question_id>/save/', views.save_exam_question, name='save_exam_question'),
    path('exams/<uuid:exam_id>/questions/<uuid:question_id>/regenerate/', views.regenerate_exam_question, name='regenerate_exam_question'),
    path('exams/<uuid:exam_id>/questions/<uuid:question_id>/delete/', views.delete_exam_question, name='delete_exam_question'),
    path('exams/<uuid:exam_id>/link-assessment/', views.link_exam_to_assessment, name='link_exam_to_assessment'),
    path('exams/<uuid:exam_id>/delete/', views.delete_exam, name='delete_exam'),
    path('exams/<uuid:exam_id>/questions/delete-all/', views.delete_all_exam_questions, name='delete_all_exam_questions'),

    # Parent Assistant
    path('parent-assistant/', views.parent_children_list, name='parent_children_list'),
    path('parent-assistant/<uuid:student_id>/', views.parent_chat_thread, name='parent_chat_thread'),

    # AI Command Center
    path('command-center/', views.ai_command_center, name='ai_command_center'),
    path('automation/<uuid:task_id>/approve/', views.approve_task, name='approve_ai_task'),

    # Academic Performance Intelligence
    path('academic-performance/', academic_performance_dashboard, name='academic_performance_dashboard'),
    path('academic-performance/reports/', academic_performance_reports, name='academic_performance_reports'),
    path('academic-performance/reports/export/csv/', export_academic_performance_csv, name='export_academic_performance_csv'),
    path('academic-performance/reports/export/print/', export_academic_performance_print, name='export_academic_performance_print'),

    # Intervention Center
    path('intervention-center/', intervention_center, name='intervention_center'),
    path('interventions/', intervention_plans, name='intervention_plans'),
    path('interventions/create/', create_intervention_plan, name='create_intervention_plan'),
    path('interventions/<uuid:plan_id>/', intervention_plan_detail, name='intervention_plan_detail'),
    path('interventions/<uuid:plan_id>/progress/', add_intervention_progress, name='add_intervention_progress'),
    path('interventions/<uuid:plan_id>/status/', update_intervention_status, name='update_intervention_status'),

    # Absence Management
    path('absences/', views.absence_list, name='absence_list'),
    path('absences/report/', views.report_absence, name='report_absence'),
    path('absences/<uuid:absence_id>/', views.cover_plan_detail, name='cover_plan_detail'),
    path('absences/<uuid:absence_id>/regenerate/', views.regenerate_cover_plan, name='regenerate_cover_plan'),
    path('absences/assignment/<uuid:assignment_id>/confirm/', views.confirm_substitute, name='confirm_substitute'),
    path('absences/assignment/<uuid:assignment_id>/unconfirm/', views.unconfirm_substitute, name='unconfirm_substitute'),
    path('absences/assignment/<uuid:assignment_id>/note/', views.save_handover_note, name='save_handover_note'),

    # Predictive Intelligence
    path('predictive/student/<uuid:student_id>/', views.predictive_student_detail, name='predictive_student_detail'),

    # API Endpoints
    path('api/interventions/<int:student_id>/', StudentInterventionView.as_view(), name='student-intervention-api'),

    # Persistent School Management Action Register
    path('management-actions/', views.management_actions_view, name='management_actions'),
    path('management-actions/create/', views.create_management_action, name='create_management_action'),
    path('management-actions/<uuid:action_id>/', views.management_action_detail, name='management_action_detail'),
    path('management-actions/<uuid:action_id>/update/', views.update_management_action, name='update_management_action'),

    # School Management Reports
    path('management-reports/', views.management_reports, name='management_reports'),
    path('management-reports/schedules/create/', views.create_management_report_schedule, name='create_management_report_schedule'),
    path('management-reports/schedules/<uuid:schedule_id>/toggle/', views.toggle_management_report_schedule, name='toggle_management_report_schedule'),
    path('management-reports/export/pdf/', views.export_management_report_pdf, name='export_management_report_pdf'),
    path('management-reports/export/csv/', views.export_management_report_csv, name='export_management_report_csv'),

    # School Improvement Planner
    path('improvement-planner/', views.school_improvement_planner, name='school_improvement_planner'),
    path('improvement-planner/create/', views.create_school_improvement_plan, name='create_school_improvement_plan'),
    path('improvement-planner/create-suggestions/', views.create_suggested_school_improvement_plans, name='create_suggested_school_improvement_plans'),
    path('improvement-planner/<uuid:plan_id>/approve/', views.approve_school_improvement_plan, name='approve_school_improvement_plan'),
    path('improvement-planner/<uuid:plan_id>/status/', views.update_school_improvement_plan_status, name='update_school_improvement_plan_status'),
    path('improvement-planner/<uuid:plan_id>/progress/', views.add_school_improvement_progress, name='add_school_improvement_progress'),
    path('improvement-planner/<uuid:plan_id>/milestones/create/', views.add_school_improvement_milestone, name='add_school_improvement_milestone'),
    path('improvement-planner/<uuid:plan_id>/milestones/<uuid:milestone_id>/update/', views.update_school_improvement_milestone, name='update_school_improvement_milestone'),

    # ============================================================
    # EXPORT ROUTES
    # ============================================================
    path('export/exam/<uuid:exam_id>/<str:format>/', export_exam, name='export_exam'),
    path('export/exam/<uuid:exam_id>/', export_exam, {'format': 'pdf'}, name='export_exam_pdf'),
    path('export/report-card/<uuid:report_card_id>/<str:format>/', export_report_card, name='export_report_card'),
    path('export/report-card/<uuid:report_card_id>/', export_report_card, {'format': 'pdf'},
         name='export_report_card_pdf'),
    path('export/risk-assessment/<uuid:assessment_id>/<str:format>/', export_risk_assessment,
         name='export_risk_assessment'),
    path('export/risk-assessment/<uuid:assessment_id>/', export_risk_assessment, {'format': 'pdf'},
         name='export_risk_assessment_pdf'),
    path('export/finance-insights/<str:format>/', export_finance_insights, name='export_finance_insights'),
    path('export/finance-insights/', export_finance_insights, {'format': 'pdf'}, name='export_finance_insights_pdf'),

]