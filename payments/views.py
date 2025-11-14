from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Loan
from .serializers import (
    LoanCreateSerializer, 
    LoanResponseSerializer, 
    PaymentSerializer,
    PaymentAdjustmentSerializer
)
from .services import LoanScheduleService
from .repositories import LoanRepository, PaymentRepository
from django.shortcuts import render
from django.views import View
import logging

logger = logging.getLogger(__name__)


class LoanListTemplateView(View):
    """
    Renders a page with a list of loans and a create button.
    """

    template_name = 'payments/loan_list.html'

    def get(self, request):
        loans = LoanRepository.get_all()
        return render(request, self.template_name, {'loans': loans})


class LoanDetailTemplateView(View):
    """
    Renders a loan detail page with its payment schedule.
    """

    template_name = 'payments/loan_detail.html'

    def get(self, request, loan_id):
        loan = LoanRepository.get_by_id(loan_id)
        if not loan:
            return render(request, '404.html', status=404)
        
        payments = PaymentRepository.get_all_by_loan(loan_id)
        return render(request, self.template_name, {'loan': loan, 'payments': payments})


class LoanAdjustTemplateView(View):
    """
    Renders an adjustment page for a given loan.
    """

    template_name = 'payments/loan_adjust.html'

    def get(self, request, loan_id):
        loan = LoanRepository.get_by_id(loan_id)
        if not loan:
            return render(request, '404.html', status=404)
        
        return render(request, self.template_name, {'loan': loan})

class LoanCreateView(APIView):
    """
    POST /api/loans/
    Creates a new loan with payment schedule
    """
    
    def post(self, request):
        serializer = LoanCreateSerializer(data=request.data)
        
        if serializer.is_valid():
            try:
                logger.info(f'Creating loan with amount {serializer.validated_data.get("amount")}')
                loan, payments = LoanScheduleService.create_loan_with_schedule(
                    serializer.validated_data
                )
                logger.info(f'Loan {loan.id} created successfully with {len(payments)} payments')

                response_data = {
                    'loan_id': loan.id,
                    'schedule': payments
                }
                
                response_serializer = LoanResponseSerializer(response_data)
                
                return Response(
                    response_serializer.data, 
                    status=status.HTTP_201_CREATED
                )
            
            except Exception as e:
                logger.error(f'Error creating loan: {str(e)}')
                return Response(
                    {'error': str(e)}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        logger.warning(f'Invalid loan creation data: {serializer.errors}')
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoanScheduleView(APIView):
    """
    GET /api/loans/{loan_id}/schedule/
    Retrieves the payment schedule for a specific loan
    """
    
    def get(self, request, loan_id):
        logger.info(f'Fetching payment schedule for loan {loan_id}')
        
        loan = LoanRepository.get_by_id(loan_id)
        if not loan:
            logger.warning(f'Loan {loan_id} not found')
            return Response(
                {'error': 'Credit not found'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        payments = PaymentRepository.get_all_by_loan(loan_id)
        logger.info(f'Retrieved {len(payments)} payments for loan {loan_id}')
        
        serializer = PaymentSerializer(payments, many=True)
        response_data = {
            'loan_id': loan.id,
            'schedule': serializer.data
        }
        
        return Response(response_data)


class PaymentAdjustView(APIView):
    """
    PATCH /api/loans/{loan_id}/payments/{payment_id}/adjust/
    Partially reduces the principal of a specific payment and recalculates subsequent interests
    """
    
    def patch(self, request, loan_id, payment_id):
        serializer = PaymentAdjustmentSerializer(data=request.data)
        
        if not serializer.is_valid():
            logger.warning(f'Invalid adjustment data for loan {loan_id}, payment {payment_id}: {serializer.errors}')
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            logger.info(f'Adjusting payment {payment_id} for loan {loan_id}')
            
            loan = LoanRepository.get_by_id(loan_id)
            if not loan:
                logger.warning(f'Loan {loan_id} not found during adjustment')
                return Response(
                    {'error': 'Credit not found'}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            reduction_amount = serializer.validated_data['reduction_amount']
            payment = LoanScheduleService.adjust_payment_principal(
                loan_id, 
                payment_id, 
                reduction_amount
            )
            logger.info(f'Payment {payment_id} adjusted by {reduction_amount}')
            
            payments = PaymentRepository.get_all_by_loan(loan_id)
            payment_serializer = PaymentSerializer(payments, many=True)
            
            return Response({
                'message': f'Payment #{payment_id} adjusted successfully',
                'schedule': payment_serializer.data
            })
        
        except ValueError as e:
            logger.warning(f'Validation error for payment adjustment: {str(e)}')
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.error(f'Unexpected error during payment adjustment: {str(e)}')
            return Response(
                {'error': f'Error: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )