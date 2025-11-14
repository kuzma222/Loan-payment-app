from django.urls import path
from .views import LoanListTemplateView, LoanDetailTemplateView, LoanAdjustTemplateView

urlpatterns = [
    path('', LoanListTemplateView.as_view(), name='loan-list'),
    path('loans/<int:loan_id>/', LoanDetailTemplateView.as_view(), name='loan-detail'),
    path('loans/<int:loan_id>/adjust/', LoanAdjustTemplateView.as_view(), name='loan-adjust'),
]
