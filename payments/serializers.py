from rest_framework import serializers
from .models import Loan, Payment
from datetime import datetime
import re

class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for payments with effective principal"""
    id = serializers.IntegerField(source='payment_number', read_only=True)
    date = serializers.DateField(source='payment_date', format='%d-%m-%Y')
    principal = serializers.SerializerMethodField() 
    
    class Meta:
        model = Payment
        fields = ['id', 'date', 'principal', 'interest']
    
    def get_principal(self, obj):
        """Returns effective principal (original - adjustment)"""
        return obj.effective_principal


class LoanCreateSerializer(serializers.ModelSerializer):
    """Credit Creation Serializer"""
    loan_start_date = serializers.DateField(input_formats=['%d-%m-%Y'], format='%d-%m-%Y')
    
    class Meta:
        model = Loan
        fields = ['amount', 'loan_start_date', 'number_of_payments', 'periodicity', 'interest_rate']

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Credit amount must be greater than 0")
        return value

    def validate_number_of_payments(self, value):
        if value <= 0:
            raise serializers.ValidationError("Payment count must be greater than 0")
        return value

    def validate_interest_rate(self, value):
        if value < 0 or value > 1:
            raise serializers.ValidationError("Interest rate must be between 0 and 1")
        return value

    def validate_periodicity(self, value):
        pattern = r'^\d+[dwm]$'
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                "Periodicity must be in the format '<number><d|w|m>' (e.g., '15d', '2w', '1m')"
            )
        return value


class LoanResponseSerializer(serializers.Serializer):
    """Response Serializer for Loan with Payment Schedule"""
    loan_id = serializers.IntegerField()
    schedule = PaymentSerializer(many=True)


class PaymentAdjustmentSerializer(serializers.Serializer):
    """Serializer for Payment Principal Adjustment"""
    reduction_amount = serializers.DecimalField(max_digits=12, decimal_places=2)

    def validate_reduction_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Reduction amount must be greater than 0")
        return value