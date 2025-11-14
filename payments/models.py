from django.db import models
from decimal import Decimal


class Loan(models.Model):
    """Credit Model"""
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Credit Amount")
    loan_start_date = models.DateField(verbose_name="Start Date")
    number_of_payments = models.IntegerField(verbose_name="Number of Payments")
    periodicity = models.CharField(max_length=10, verbose_name="Periodicity")
    interest_rate = models.DecimalField(max_digits=5, decimal_places=4, verbose_name="Periodic Interest Rate")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creation Date")

    class Meta:
        verbose_name = "Credit"
        verbose_name_plural = "Credits"
        ordering = ['-created_at']

    def __str__(self):
        return f"Loan #{self.id} - {self.amount}"


class Payment(models.Model):
    """Payment Model"""
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='payments', verbose_name="Credit")
    payment_number = models.IntegerField(verbose_name="Payment Number")
    payment_date = models.DateField(verbose_name="Payment Date")
    principal = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Body")
    interest = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Percent")
    principal_adjustment = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('0.00'), 
        verbose_name="Body Adjustment"
    )
    is_modified = models.BooleanField(default=False, verbose_name="Changed")

    class Meta:
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        ordering = ['payment_number']
        unique_together = ['loan', 'payment_number']

    def __str__(self):
        return f"Payment #{self.payment_number} for Loan #{self.loan_id}"

    @property
    def effective_principal(self):
        """Effective principal after adjustment"""
        return self.principal - self.principal_adjustment