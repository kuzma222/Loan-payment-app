from django.test import TestCase, override_settings
from decimal import Decimal
from datetime import date
from .models import Payment
from .services import LoanScheduleService

@override_settings(
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'test-cache',
        }
    }
)

class LoanScheduleCreationTests(TestCase):
    """Tests for loan schedule generation"""

    def test_create_loan_with_schedule_monthly(self):
        """Should create loan with correct monthly payment schedule"""
        loan_data = {
            'amount': Decimal('10000.00'),
            'loan_start_date': date(2025, 1, 1),
            'number_of_payments': 12,
            'periodicity': '1m',
            'interest_rate': Decimal('0.1200'),
        }
        
        loan, payments = LoanScheduleService.create_loan_with_schedule(loan_data)
        
        self.assertEqual(loan.amount, Decimal('10000.00'))
        self.assertEqual(loan.number_of_payments, 12)
        
        self.assertEqual(len(payments), 12)
        self.assertEqual(Payment.objects.filter(loan=loan).count(), 12)
        
        first_payment = payments[0]
        self.assertEqual(first_payment.payment_number, 1)
        self.assertEqual(first_payment.payment_date, date(2025, 2, 1))
        self.assertEqual(first_payment.principal, Decimal('833.33'))
        self.assertEqual(first_payment.interest, Decimal('100.00'))
        
        last_payment = payments[-1]
        self.assertLess(last_payment.interest, first_payment.interest)

    def test_create_loan_with_weekly_periodicity(self):
        """Should calculate correct dates for weekly payments"""
        loan_data = {
            'amount': Decimal('1000.00'),
            'loan_start_date': date(2025, 1, 1),
            'number_of_payments': 4,
            'periodicity': '1w',
            'interest_rate': Decimal('0.1040'),
        }
        
        loan, payments = LoanScheduleService.create_loan_with_schedule(loan_data)
        
        self.assertEqual(payments[0].payment_date, date(2025, 1, 8))
        self.assertEqual(payments[1].payment_date, date(2025, 1, 15))
        self.assertEqual(payments[2].payment_date, date(2025, 1, 22))
        self.assertEqual(payments[3].payment_date, date(2025, 1, 29))

    def test_principal_distribution_is_equal(self):
        """Should distribute principal equally across all payments"""
        loan_data = {
            'amount': Decimal('12000.00'),
            'loan_start_date': date(2025, 1, 1),
            'number_of_payments': 6,
            'periodicity': '1m',
            'interest_rate': Decimal('0.0600'),
        }
        
        loan, payments = LoanScheduleService.create_loan_with_schedule(loan_data)
        
        expected_principal = Decimal('2000.00')
        for payment in payments:
            self.assertEqual(payment.principal, expected_principal)


class PaymentAdjustmentTests(TestCase):
    """Tests for payment adjustment and interest recalculation"""

    def setUp(self):
        """Create a loan with schedule for testing adjustments"""
        self.loan_data = {
            'amount': Decimal('10000.00'),
            'loan_start_date': date(2025, 1, 1),
            'number_of_payments': 10,
            'periodicity': '1m',
            'interest_rate': Decimal('0.1200'),
        }
        self.loan, self.payments = LoanScheduleService.create_loan_with_schedule(
            self.loan_data
        )

    def test_adjust_payment_principal(self):
        """Should adjust payment principal and mark as modified"""
        reduction_amount = Decimal('100.00')
        
        payment = LoanScheduleService.adjust_payment_principal(
            self.loan.id, 
            3, 
            reduction_amount
        )
        
        payment.refresh_from_db()
        self.assertEqual(payment.principal_adjustment, reduction_amount)
        self.assertTrue(payment.is_modified)
        self.assertEqual(payment.effective_principal, Decimal('900.00'))

    def test_interest_recalculation_after_adjustment(self):
        """Should recalculate interest for subsequent payments after adjustment"""
        payment_4_before = Payment.objects.get(loan=self.loan, payment_number=4)
        initial_interest_p4 = payment_4_before.interest
        
        LoanScheduleService.adjust_payment_principal(
            self.loan.id, 
            3, 
            Decimal('200.00')
        )
        
        payment_4_after = Payment.objects.get(loan=self.loan, payment_number=4)
        self.assertGreater(payment_4_after.interest, initial_interest_p4)

    def test_adjustment_exceeds_principal_raises_error(self):
        """Should raise error when adjustment exceeds payment principal"""
        payment = Payment.objects.get(loan=self.loan, payment_number=1)
        excessive_amount = payment.principal + Decimal('1.00')
        
        with self.assertRaises(ValueError) as context:
            LoanScheduleService.adjust_payment_principal(
                self.loan.id,
                1,
                excessive_amount
            )
        
        self.assertIn('exceeds', str(context.exception))

    def test_adjustment_nonexistent_payment_raises_error(self):
        """Should raise error for non-existent payment"""
        with self.assertRaises(ValueError) as context:
            LoanScheduleService.adjust_payment_principal(
                self.loan.id,
                999,
                Decimal('100.00')
            )
        
        self.assertIn('not found', str(context.exception))

    def test_multiple_adjustments_accumulate(self):
        """Should accumulate multiple adjustments to same payment"""
        LoanScheduleService.adjust_payment_principal(
            self.loan.id, 
            5, 
            Decimal('50.00')
        )
        LoanScheduleService.adjust_payment_principal(
            self.loan.id, 
            5, 
            Decimal('30.00')
        )
        
        payment = Payment.objects.get(loan=self.loan, payment_number=5)
        self.assertEqual(payment.principal_adjustment, Decimal('80.00'))
        self.assertEqual(payment.effective_principal, Decimal('920.00'))


class PeriodicityParsingTests(TestCase):
    """Tests for periodicity parsing and date calculations"""

    def test_parse_valid_periodicity_formats(self):
        """Should correctly parse valid periodicity formats"""
        test_cases = [
            ('1d', (1, 'd')),
            ('7d', (7, 'd')),
            ('1w', (1, 'w')),
            ('2w', (2, 'w')),
            ('1m', (1, 'm')),
            ('3m', (3, 'm')),
        ]
        
        for periodicity, expected in test_cases:
            with self.subTest(periodicity=periodicity):
                result = LoanScheduleService.parse_periodicity(periodicity)
                self.assertEqual(result, expected)

    def test_parse_invalid_periodicity_raises_error(self):
        """Should raise error for invalid periodicity format"""
        invalid_formats = ['1y', 'monthly', '1', 'm1', '']
        
        for invalid_format in invalid_formats:
            with self.subTest(format=invalid_format):
                with self.assertRaises(ValueError):
                    LoanScheduleService.parse_periodicity(invalid_format)

    def test_get_periods_per_year(self):
        """Should calculate correct periods per year"""
        test_cases = [
            ('1d', 365),
            ('1w', 52),
            ('2w', 26),
            ('1m', 12),
            ('3m', 4),
        ]
        
        for periodicity, expected_periods in test_cases:
            with self.subTest(periodicity=periodicity):
                result = LoanScheduleService.get_periods_per_year(periodicity)
                self.assertEqual(result, expected_periods)
