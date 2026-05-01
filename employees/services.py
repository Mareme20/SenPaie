import json
from decimal import Decimal, ROUND_HALF_UP
from django.core.serializers.json import DjangoJSONEncoder
from .models import Employee, Payslip

class PayrollCalculator:
    def __init__(self, contract):
        self.contract = contract
        self.employee = contract.employee
        self.HOURS_PER_MONTH = Decimal('173.33')

    def calculate_absence_deduction(self):
        absences = self.employee.attendances.filter(type_absence='ABSENCE_NJ', is_deductible=True)
        total_days = sum(a.days_count for a in absences)
        if total_days == 0: return Decimal('0')
        deduction = (self.contract.base_salary / Decimal('30')) * Decimal(total_days)
        return deduction.quantize(Decimal('0'), rounding=ROUND_HALF_UP)

    def calculate_overtime_pay(self):
        overtimes = self.employee.overtimes.filter(is_paid=False)
        total_ot_pay = Decimal('0')
        hourly_rate = self.contract.base_salary / self.HOURS_PER_MONTH
        for ot in overtimes:
            amount = (Decimal(str(ot.hours_count)) * hourly_rate) * Decimal(str(ot.rate))
            total_ot_pay += amount
        return total_ot_pay.quantize(Decimal('0'), rounding=ROUND_HALF_UP)

    def calculate_ipres(self, gross_taxable):
        base_rg = min(gross_taxable, Decimal('256000'))
        return (base_rg * Decimal('0.056')).quantize(Decimal('0'), rounding=ROUND_HALF_UP)

    def get_fiscal_parts(self):
        parts = Decimal('1.0')
        if self.employee.marital_status == 'marie': parts += Decimal('0.5')
        parts += (Decimal(str(self.employee.children_count)) * Decimal('0.5'))
        return min(parts, Decimal('5.0'))
    
    def calculate_patronal_charges(self, gross_taxable):
        base_rg = min(gross_taxable, Decimal('256000'))
        ipres_patronal_rg = (base_rg * Decimal('0.084')).quantize(Decimal('0'), rounding=ROUND_HALF_UP)
        base_css = min(gross_taxable, Decimal('63000'))
        css_pf = (base_css * Decimal('0.07')).quantize(Decimal('0'), rounding=ROUND_HALF_UP)
        css_at = (base_css * Decimal('0.01')).quantize(Decimal('0'), rounding=ROUND_HALF_UP)
        cfce = (gross_taxable * Decimal('0.03')).quantize(Decimal('0'), rounding=ROUND_HALF_UP)
        return {
            "ipres_patronal": ipres_patronal_rg,
            "css_pf": css_pf,
            "css_at": css_at,
            "cfce": cfce,
            "total_patronal": ipres_patronal_rg + css_pf + css_at + cfce
        }

    def calculate_ir(self, net_taxable):
        base_after_allowance = net_taxable * Decimal('0.9')
        parts = self.get_fiscal_parts()
        revenue_per_part = base_after_allowance / parts
        impot = Decimal('0')
        tranches = [
            (50000, 0, Decimal('0')),
            (125000, 50000, Decimal('0.20')),
            (333333, 125000, Decimal('0.30')),
            (666667, 333333, Decimal('0.35')),
            (1125000, 666667, Decimal('0.37')),
            (float('inf'), 1125000, Decimal('0.40')),
        ]
        for haute, basse, taux in tranches:
            if revenue_per_part > basse:
                imposable = min(revenue_per_part, Decimal(str(haute))) - Decimal(str(basse))
                impot += imposable * taux
        return (impot * parts).quantize(Decimal('0'), rounding=ROUND_HALF_UP)

    def calculate_loan_deductions(self):
        active_loans = self.employee.loans.filter(is_active=True)
        return sum(loan.monthly_repayment for loan in active_loans)

    def calculate_termination_indemnity(self, seniority_years, smm):
        indemnity = Decimal('0')
        tranches = [(5, Decimal('0.25')), (10, Decimal('0.30')), (float('inf'), Decimal('0.40'))]
        # Logique simplifiée des tranches CCNI
        remaining_years = seniority_years
        if remaining_years > 10:
            indemnity += (remaining_years - 10) * smm * Decimal('0.40')
            remaining_years = 10
        if remaining_years > 5:
            indemnity += (remaining_years - 5) * smm * Decimal('0.30')
            remaining_years = 5
        indemnity += remaining_years * smm * Decimal('0.25')
        return indemnity.quantize(Decimal('0'), rounding=ROUND_HALF_UP)

    def get_pay_slip_data(self):
        base_initial = self.contract.base_salary
        absence_deduction = self.calculate_absence_deduction()
        overtime_total = self.calculate_overtime_pay()
        primes = self.contract.housing_allowance + self.contract.other_allowances
        gross_taxable = (base_initial - absence_deduction) + overtime_total + primes
        ipres = self.calculate_ipres(gross_taxable)
        ir = self.calculate_ir(gross_taxable - ipres)
        loans = self.calculate_loan_deductions()
        transport = self.contract.transport_allowance
        net_to_pay = (gross_taxable + transport) - (ipres + ir + loans)
        return {
            "base_salary": base_initial,
            "absence_deduction": absence_deduction,
            "overtime_total": overtime_total,
            "gross_taxable": gross_taxable,
            "ipres_employee": ipres,
            "ir_amount": ir,
            "loan_deductions": loans,
            "transport": transport,
            "net_to_pay": max(net_to_pay, Decimal('0')),
            "fiscal_parts": self.get_fiscal_parts(),
            "employer_cost": self.calculate_patronal_charges(gross_taxable)
        }

# Fonction utilitaire (hors de la classe)
def close_payroll_period(period):
    if period.is_closed: return False
    employees = Employee.objects.filter(company=period.company, is_active=True)
    for emp in employees:
        if hasattr(emp, 'contract'):
            calc = PayrollCalculator(emp.contract)
            data = calc.get_pay_slip_data()
            data_json = json.loads(json.dumps(data, cls=DjangoJSONEncoder))
            Payslip.objects.create(
                period=period, employee=emp,
                gross_taxable=data['gross_taxable'],
                net_to_pay=data['net_to_pay'],
                data_json=data_json
            )
            emp.overtimes.filter(is_paid=False).update(is_paid=True)
    period.is_closed = True
    period.save()
    return True
