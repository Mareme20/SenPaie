from django import forms
from .models import Company, Department

class CompanyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update({'class': 'form-check-input'})
            else:
                field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Company
        fields = ['name', 'ninea', 'num_employeur_ipres', 'address', 'logo']
        labels = {
            'name': 'Nom de l\'entreprise',
            'ninea': 'NINEA',
            'num_employeur_ipres': 'Numéro employeur IPRES',
            'address': 'Adresse',
            'logo': 'Logo',
        }
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2}),
        }

class DepartmentForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})

    class Meta:
        model = Department
        fields = ['name']
        labels = {
            'name': 'Nom du département',
        }

