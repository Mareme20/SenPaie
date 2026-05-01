def close_payroll_month(employee_queryset):
    """Action de fin de mois : réduit le solde des prêts actifs"""
    for employee in employee_queryset:
        active_loans = employee.loans.filter(is_active=True)
        for loan in active_loans:
            loan.remaining_balance -= loan.monthly_repayment
            if loan.remaining_balance <= 0:
                loan.remaining_balance = 0
                loan.is_active = False
            loan.save()
