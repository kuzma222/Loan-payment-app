from django.urls import path
from .views import LoanCreateView, LoanScheduleView, PaymentAdjustView

urlpatterns = [
    path('loans/', LoanCreateView.as_view(), name='loan-create'),
    path('loans/<int:loan_id>/schedule/', LoanScheduleView.as_view(), name='loan-schedule'),
    path('loans/<int:loan_id>/payments/<int:payment_id>/adjust/', PaymentAdjustView.as_view(), name='payment-adjust'),
]