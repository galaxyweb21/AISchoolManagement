from types import SimpleNamespace
from unittest.mock import Mock

from django.test import SimpleTestCase
from django.db.models import Q

from ai_engine.models import SchoolManagementAction, SchoolManagementActionUpdate
from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence
from ai_engine.views.management_actions import _allowed_domains, _can_manage, _visible_actions


class SchoolManagementActionModelTests(SimpleTestCase):
    def test_action_is_school_scoped_and_uses_uuid_primary_key(self):
        self.assertTrue(SchoolManagementAction._meta.get_field("id").primary_key)
        self.assertEqual(SchoolManagementAction._meta.get_field("id").get_internal_type(), "UUIDField")
        self.assertEqual(SchoolManagementAction._meta.get_field("school").remote_field.model._meta.label, "school.School")

    def test_action_has_explicit_status_and_priority_lifecycle(self):
        self.assertEqual(
            [value for value, _label in SchoolManagementAction.STATUS_CHOICES],
            ["PENDING", "IN_PROGRESS", "BLOCKED", "COMPLETED", "CANCELLED"],
        )
        self.assertEqual(
            [value for value, _label in SchoolManagementAction.PRIORITY_CHOICES],
            ["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        )

    def test_update_model_records_status_and_evidence_history(self):
        self.assertTrue(SchoolManagementActionUpdate._meta.get_field("action").many_to_one)
        self.assertTrue(SchoolManagementActionUpdate._meta.get_field("previous_status"))
        self.assertTrue(SchoolManagementActionUpdate._meta.get_field("new_status"))
        self.assertTrue(SchoolManagementActionUpdate._meta.get_field("evidence_reference"))


class SchoolManagementActionPermissionTests(SimpleTestCase):
    def test_allowed_domains_follow_existing_ai_permissions(self):
        user = SimpleNamespace(
            is_authenticated=True,
            role="SCHOOL_ADMIN",
        )
        # The permission service is patched so this test does not depend on a
        # particular role-policy fixture or database setup.
        from unittest.mock import patch
        permissions = SimpleNamespace(
            can_view_attendance=True,
            can_view_student_results=True,
            can_view_class_results=True,
            can_view_classes=False,
            can_view_finance=False,
            can_view_fees=False,
            can_view_staff=True,
            can_view_school_intelligence=False,
        )
        with patch("ai_engine.views.management_actions.get_ai_permissions", return_value=permissions):
            self.assertEqual(
                _allowed_domains(user),
                ["attendance", "academics", "staff"],
            )

    def test_management_permission_is_role_and_domain_specific(self):
        self.assertTrue(_can_manage(SimpleNamespace(role="HOD"), "academics", ["academics"]))
        self.assertFalse(_can_manage(SimpleNamespace(role="TEACHER"), "academics", ["academics"]))
        self.assertFalse(_can_manage(SimpleNamespace(role="BURSAR"), "academics", ["academics"]))
        self.assertTrue(_can_manage(SimpleNamespace(role="BURSAR"), "finance", ["finance"]))

    def test_management_roles_cannot_manage_outside_their_operational_domains(self):
        cases = (
            ("BURSAR", "academics", ["academics"], False),
            ("BURSAR", "attendance", ["attendance"], False),
            ("HOD", "finance", ["finance"], False),
            ("HEADMASTER", "finance", ["finance"], False),
            ("ACCOUNTANT", "finance", ["finance"], False),
            ("SCHOOL_ADMIN", "finance", ["finance"], True),
            ("HEADMASTER", "academics", ["academics"], True),
        )
        for role, domain, domains, expected in cases:
            with self.subTest(role=role, domain=domain):
                self.assertEqual(
                    _can_manage(SimpleNamespace(role=role), domain, domains),
                    expected,
                )

    def test_assigned_action_tracking_does_not_grant_global_domain_access(self):
        user = SimpleNamespace(role="TEACHER")
        self.assertFalse(_can_manage(user, "finance", ["finance"]))
        self.assertFalse(_can_manage(user, "academics", ["academics"]))

    def test_teacher_action_queryset_is_limited_to_created_or_assigned_records(self):
        from unittest.mock import patch
        user = SimpleNamespace(role="TEACHER")
        school = SimpleNamespace(pk=17)
        queryset = Mock()
        queryset.filter.return_value = queryset
        queryset.select_related.return_value = queryset
        with patch("ai_engine.views.management_actions.SchoolManagementAction.objects.filter", return_value=queryset) as manager_filter:
            request = SimpleNamespace(user=user)
            _visible_actions(request, school, ["attendance", "academics"])
        manager_filter.assert_called_once_with(school=school, domain__in=["attendance", "academics"])
        queryset.filter.assert_called_once_with(Q(assigned_to=user) | Q(created_by=user))

    def test_school_wide_admin_action_queryset_stays_school_scoped(self):
        from unittest.mock import patch
        user = SimpleNamespace(role="SCHOOL_ADMIN")
        school = SimpleNamespace(pk=21)
        queryset = Mock()
        queryset.select_related.return_value = queryset
        with patch("ai_engine.views.management_actions.SchoolManagementAction.objects.filter", return_value=queryset) as manager_filter:
            _visible_actions(SimpleNamespace(user=user), school, ["attendance", "academics"])
        manager_filter.assert_called_once_with(school=school, domain__in=["attendance", "academics"])
        queryset.filter.assert_not_called()


class CopilotManagementActionTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(
            user=SimpleNamespace(role="TEACHER"),
            school=SimpleNamespace(pk=1),
        )

    def test_action_register_question_is_recognized_but_denied_without_domain_access(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.school_management_action_intelligence("Show the overdue actions")
        self.assertEqual(result["mode"], "permission_denied")
        self.assertIn("permission", result["answer"].lower())

    def test_action_register_intent_is_checked_before_predictive_school_analysis(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Show me the overdue management actions")
        self.assertEqual(result["mode"], "permission_denied")
        self.assertEqual(self.engine.can.call_count, 5)

    def test_unrelated_question_is_not_captured_by_action_register_handler(self):
        self.assertIsNone(
            self.engine.school_management_action_intelligence("What is the current academic term?")
        )

    def test_management_review_query_is_recognized_and_permission_checked(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.school_management_action_intelligence("Give me the management review summary")
        self.assertEqual(result["mode"], "permission_denied")

    def test_escalation_query_is_recognized_and_permission_checked(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.school_management_action_intelligence("Which actions need escalation?")
        self.assertEqual(result["mode"], "permission_denied")

    def test_direct_action_handler_normalizes_question_text(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.school_management_action_intelligence(
            "WHICH ACTIONS NEED ESCALATION?"
        )
        self.assertEqual(result["mode"], "permission_denied")

    def test_answer_routes_escalation_intent_before_other_handlers(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Which actions need escalation?")
        self.assertEqual(result["mode"], "permission_denied")
        self.assertEqual(self.engine.can.call_count, 5)


class ManagementActionEscalationPolicyTests(SimpleTestCase):
    def test_one_to_seven_days_overdue_is_routine_follow_up(self):
        from ai_engine.services.management_action_intelligence import ManagementActionIntelligence
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(4),
            ("FOLLOW_UP", "Routine follow-up"),
        )

    def test_eight_to_fourteen_days_overdue_requires_manager_review(self):
        from ai_engine.services.management_action_intelligence import ManagementActionIntelligence
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(8),
            ("MANAGER_REVIEW", "Manager review required"),
        )
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(14)[0],
            "MANAGER_REVIEW",
        )

    def test_fifteen_or_more_days_overdue_is_urgent(self):
        from ai_engine.services.management_action_intelligence import ManagementActionIntelligence
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(15),
            ("URGENT", "Urgent management escalation"),
        )
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(60)[0],
            "URGENT",
        )

    def test_negative_overdue_days_are_clamped_to_routine_follow_up(self):
        from ai_engine.services.management_action_intelligence import ManagementActionIntelligence
        self.assertEqual(
            ManagementActionIntelligence.escalation_level(-3)[0],
            "FOLLOW_UP",
        )
