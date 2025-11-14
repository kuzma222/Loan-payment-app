from typing import Optional, List
from django.core.cache import cache
from .models import Loan, Payment
import logging

logger = logging.getLogger(__name__)


class CacheService:
    """Centralized cache management"""
    
    CACHE_TTL = 300
    LOANS_LIST_KEY = 'loans_list'
    
    @staticmethod
    def get_loan_schedule_key(loan_id: int) -> str:
        return f'loan_schedule_{loan_id}'
    
    @staticmethod
    def invalidate_loan_list():
        try:
            cache.delete(CacheService.LOANS_LIST_KEY)
            logger.debug('Loans list cache invalidated')
        except Exception as e:
            logger.warning(f'Cache invalidation failed: {e}')
    
    @staticmethod
    def invalidate_loan_schedule(loan_id: int):
        try:
            cache_key = CacheService.get_loan_schedule_key(loan_id)
            cache.delete(cache_key)
            logger.debug(f'Loan schedule cache invalidated for loan {loan_id}')
        except Exception as e:
            logger.warning(f'Cache invalidation failed for loan {loan_id}: {e}')
    
    @staticmethod
    def get_cached_data(key: str):
        try:
            return cache.get(key)
        except Exception as e:
            logger.warning(f'Cache get failed: {e}')
            return None
    
    @staticmethod
    def set_cached_data(key: str, data, ttl: int = CACHE_TTL):
        try:
            cache.set(key, data, ttl)
        except Exception as e:
            logger.warning(f'Cache set failed: {e}')


class LoanRepository:
    """Repository for Loan model data access"""
    
    @staticmethod
    def get_by_id(loan_id: int) -> Optional[Loan]:
        try:
            return Loan.objects.get(id=loan_id)
        except Loan.DoesNotExist:
            return None
    
    @staticmethod
    def get_all() -> List[Loan]:
        cache_key = CacheService.LOANS_LIST_KEY
        loans = CacheService.get_cached_data(cache_key)
        
        if loans is None:
            logger.info('Loans list cache miss, fetching from database')
            loans = list(Loan.objects.all().order_by('-created_at'))
            CacheService.set_cached_data(cache_key, loans)
        else:
            logger.debug('Loans list served from cache')
        
        return loans
    
    @staticmethod
    def create(loan_data: dict) -> Loan:
        loan = Loan.objects.create(**loan_data)
        CacheService.invalidate_loan_list()
        return loan
    
    @staticmethod
    def delete(loan_id: int):
        loan = LoanRepository.get_by_id(loan_id)
        if loan:
            loan.delete()
            CacheService.invalidate_loan_list()
            CacheService.invalidate_loan_schedule(loan_id)


class PaymentRepository:
    """Repository for Payment model data access"""
    
    @staticmethod
    def get_by_loan_and_number(loan_id: int, payment_number: int) -> Optional[Payment]:
        try:
            return Payment.objects.get(loan_id=loan_id, payment_number=payment_number)
        except Payment.DoesNotExist:
            return None
    
    @staticmethod
    def get_all_by_loan(loan_id: int) -> List[Payment]:
        cache_key = CacheService.get_loan_schedule_key(loan_id)
        payments = CacheService.get_cached_data(cache_key)
        
        if payments is None:
            logger.info(f'Payment schedule cache miss for loan {loan_id}, fetching from database')
            payments = list(Payment.objects.filter(loan_id=loan_id).order_by('payment_number'))
            CacheService.set_cached_data(cache_key, payments)
        else:
            logger.debug(f'Payment schedule for loan {loan_id} served from cache')
        
        return payments
    
    @staticmethod
    def get_payments_from(loan_id: int, start_payment_number: int) -> List[Payment]:
        return list(Payment.objects.filter(
            loan_id=loan_id,
            payment_number__gte=start_payment_number
        ).order_by('payment_number'))
    
    @staticmethod
    def get_payments_before(loan_id: int, payment_number: int) -> List[Payment]:
        return list(Payment.objects.filter(
            loan_id=loan_id,
            payment_number__lt=payment_number
        ))
    
    @staticmethod
    def create(payment_data: dict) -> Payment:
        payment = Payment.objects.create(**payment_data)
        CacheService.invalidate_loan_schedule(payment.loan_id)
        return payment
    
    @staticmethod
    def bulk_create(payments_data: List[dict], loan_id: int) -> List[Payment]:
        payments = [Payment(**data) for data in payments_data]
        created_payments = Payment.objects.bulk_create(payments)
        CacheService.invalidate_loan_schedule(loan_id)
        return created_payments
    
    @staticmethod
    def update(payment: Payment):
        payment.save()
        CacheService.invalidate_loan_schedule(payment.loan_id)

