from rest_framework import serializers
from .models import Employee, Contract
from .services import PayrollCalculator

class ContractSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contract
        fields = '__all__'

class EmployeeSerializer(serializers.ModelSerializer):
    contract = ContractSerializer(read_only=True)
    payroll_preview = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        fields = [
            'id', 'registration_number', 'first_name', 'last_name', 
            'email', 'nin', 'marital_status', 'children_count', 
            'contract', 'payroll_preview'
        ]

    def get_payroll_preview(self, obj):
        """Affiche une simulation du bulletin dans l'API"""
        if hasattr(obj, 'contract'):
            calculator = PayrollCalculator(obj.contract)
            return calculator.get_pay_slip_data()
        return None
