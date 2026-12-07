# hospital_analytics/views_ui.py
from django.views.generic import TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin

class HospitalDashboardView(LoginRequiredMixin, TemplateView):
    """
    Renders the frontend dashboard page for hospital bed occupancy and analytics.
    """
    template_name = 'hospital_analytics/dashboard.html'