from django import forms
from .models import Employee, Contract, Attendance, Overtime, PayrollPeriod, AdaptedDepartment, LeaveRequest

class EmployeeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Employee
        fields = [
            'first_name', 'last_name', 'email', 'phone', 'nin', 'address',
            'marital_status', 'children_count',
            'bank_name', 'bank_code', 'branch_code', 'account_number', 'rib_key'
        ]
        labels = {
            'first_name': 'Prénom',
            'last_name': 'Nom',
            'email': 'Email',
            'phone': 'Téléphone',
            'nin': 'NIN',
            'address': 'Adresse',
            'marital_status': 'État civil',
            'children_count': "Nombre d'enfants",
        }
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Adresse complète'}),
            'marital_status': forms.Select(attrs={'class': 'form-select'}),
        }

class ContractForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect)):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Contract
        fields = [
            'department', 'adapted_department', 'job_title', 'start_date', 'end_date', 'contract_type',
            'base_salary', 'transport_allowance', 'housing_allowance', 'other_allowances',
            'has_ipres_rg', 'has_ipres_rcc'
        ]
        labels = {
            'department': 'Département',
            'adapted_department': 'Département adapté',
            'job_title': 'Poste / Fonction',
            'start_date': 'Date de début',
            'end_date': 'Date de fin',
            'contract_type': 'Type de contrat',
            'base_salary': 'Salaire de base',
            'transport_allowance': 'Indemnité de transport',
            'housing_allowance': 'Indemnité de logement',
            'other_allowances': 'Autres indemnités',
        }
class AttendanceForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Attendance
        fields = ['employee', 'type_absence', 'start_date', 'end_date', 'days_count', 'is_deductible', 'reason', 'justification_file']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 3}),
        }

class OvertimeForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Overtime
        fields = ['employee', 'hours_count', 'rate', 'date_performed', 'is_paid']
        widgets = {
            'date_performed': forms.DateInput(attrs={'type': 'date'}),
        }

class PayrollPeriodForm(forms.ModelForm):
    class Meta:
        model = PayrollPeriod
        fields = ['month', 'year']
        widgets = {
            'month': forms.Select(choices=[(i, i) for i in range(1, 13)], attrs={'class': 'form-select'}),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'min': 2024, 'max': 2030}),
        }

class AdaptedDepartmentForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = AdaptedDepartment
        fields = ['name', 'description']
        labels = {
            'name': 'Nom du département adapté',
            'description': 'Description',
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

class LeaveRequestForm(forms.ModelForm):
    """Formulaire pour demande de congé"""
    def __init__(self, *args, **kwargs):
        company = kwargs.pop('company', None)
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})
        
        # Filter employees by company
        if company:
            self.fields['employee'].queryset = Employee.objects.filter(company=company, is_active=True)

    class Meta:
        model = LeaveRequest
        fields = ['employee', 'leave_type', 'start_date', 'end_date', 'days_requested', 'reason']
        labels = {
            'employee': 'Employé',
            'leave_type': 'Type de congé',
            'start_date': 'Date de début',
            'end_date': 'Date de fin',
            'days_requested': 'Jours demandés',
            'reason': 'Motif',
        }
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 3}),
        }

class LeaveApprovalForm(forms.ModelForm):
    """Formulaire pour approbation/rejet de congé"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = LeaveRequest
        fields = ['manager_comment', 'rh_comment', 'rejection_reason']
        labels = {
            'manager_comment': 'Commentaire manager',
            'rh_comment': 'Commentaire RH',
            'rejection_reason': 'Motif de rejet',
        }
        widgets = {
            'manager_comment': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Commentaire (optionnel)'}),
            'rh_comment': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Commentaire RH (optionnel)'}),
            'rejection_reason': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Motif du rejet (obligatoire si rejeté)'}),
        }
