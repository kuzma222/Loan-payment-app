from decimal import Decimal
from datetime import timedelta
from dateutil.relativedelta import relativedelta
from .models import Loan, Payment
from .repositories import LoanRepository, PaymentRepository, CacheService
import re
import logging

logger = logging.getLogger(__name__)

class LoanScheduleService:
    """Service for Loan Schedule Management"""

    @staticmethod
    def parse_periodicity(periodicity: str) -> tuple:
        """Parses periodicity string into number and unit"""
        match = re.match(r'^(\d+)([dwm])$', periodicity)
        if not match:
            raise ValueError(f"Wrong format for periodiocity: {periodicity}")
        
        number = int(match.group(1))
        unit = match.group(2)
        return number, unit

    @staticmethod
    def calculate_next_date(start_date, periodicity: str, payment_number: int):
        """Calculates the next payment date based on periodicity and payment number """
        number, unit = LoanScheduleService.parse_periodicity(periodicity)
        
        match unit:
            case 'd':
                return start_date + timedelta(days=number * payment_number)  
            case 'w':
                return start_date + timedelta(weeks=number * payment_number)
            case 'm':
                return start_date + relativedelta(months=number * payment_number)
        
        raise ValueError(f"Invalid unit value: {unit}")

    @staticmethod
    def get_periods_per_year(periodicity: str) -> int:
        """Returns number of periods per year based on periodicity"""
        number, unit = LoanScheduleService.parse_periodicity(periodicity)
        
        match unit:
            case 'd':
                return int(365 / number) 
            case 'w':
                return int(52 / number)
            case 'm':
                return int(12 / number)
        
        return 12  

    @staticmethod
    def calculate_declining_balance_schedule(loan: Loan) -> list:
        """Calculates payment schedule using declining balance method"""
        payments_data = []
 
        principal_per_payment = loan.amount / Decimal(loan.number_of_payments)
 
        periods_per_year = LoanScheduleService.get_periods_per_year(loan.periodicity)

        remaining_balance = loan.amount
        
        for i in range(1, loan.number_of_payments + 1):

            payment_date = LoanScheduleService.calculate_next_date(
                loan.loan_start_date, 
                loan.periodicity, 
                i
            )

            interest = remaining_balance * (loan.interest_rate / Decimal(periods_per_year))
            interest = interest.quantize(Decimal('0.01'))

            principal = principal_per_payment.quantize(Decimal('0.01'))
            
            payments_data.append({
                'payment_number': i,
                'payment_date': payment_date,
                'principal': principal,
                'interest': interest,
            })
            
            remaining_balance -= principal
        
        return payments_data

    @staticmethod
    def create_loan_with_schedule(loan_data: dict) -> tuple:
        """Creates a loan and its payment schedule"""
        logger.info(f'Creating loan with schedule: amount={loan_data.get("amount")}, payments={loan_data.get("number_of_payments")}')
        loan = LoanRepository.create(loan_data)
        logger.debug(f'Loan {loan.id} created')

        schedule_data = LoanScheduleService.calculate_declining_balance_schedule(loan)

        payments_to_create = [{'loan': loan, **payment_data} for payment_data in schedule_data]
        payments = PaymentRepository.bulk_create(payments_to_create, loan.id)
        
        logger.info(f'Created {len(payments)} payments for loan {loan.id}')
        return loan, payments

    @staticmethod
    def recalculate_interest_from_payment(loan: Loan, start_payment_number: int):
        """Recalculates interest for payments starting from a specific payment number"""
        payments = PaymentRepository.get_payments_from(loan.id, start_payment_number)
        previous_payments = PaymentRepository.get_payments_before(loan.id, start_payment_number)
        
        remaining_balance = loan.amount
        for prev_payment in previous_payments:
            remaining_balance -= prev_payment.effective_principal

        periods_per_year = LoanScheduleService.get_periods_per_year(loan.periodicity)
        
        for payment in payments:
            interest = remaining_balance * (loan.interest_rate / Decimal(periods_per_year))
            payment.interest = interest.quantize(Decimal('0.01'))
            PaymentRepository.update(payment)
            remaining_balance -= payment.effective_principal

    @staticmethod
    def adjust_payment_principal(loan_id: int, payment_number: int, reduction_amount: Decimal):
        """Adjusts the principal of a specific payment and recalculates subsequent interests"""
        payment = PaymentRepository.get_by_loan_and_number(loan_id, payment_number)
        
        if not payment:
            logger.error(f'Payment {payment_number} not found for loan {loan_id}')
            raise ValueError(f"Payment #{payment_number} not found")
        
        logger.info(f'Adjusting payment {payment_number} for loan {loan_id} by {reduction_amount}')

        if reduction_amount > payment.principal:
            logger.warning(f'Adjustment {reduction_amount} exceeds principal {payment.principal} for payment {payment_number}')
            raise ValueError(
                f"Amount of adjustment ({reduction_amount}) exceeds payment body ({payment.principal})"
            )

        payment.principal_adjustment += reduction_amount
        payment.is_modified = True
        PaymentRepository.update(payment)
        logger.debug(f'Payment {payment_number} adjustment saved, recalculating interest')

        LoanScheduleService.recalculate_interest_from_payment(payment.loan, payment_number)
        logger.info(f'Interest recalculated for payment {payment_number} onwards')
        
        return payment