import csv
from django.http import HttpResponse
from decimal import Decimal
from employees.services import PayrollCalculator

def generate_ipres_csv(employees_queryset, period_name="Mars 2024"):
    """
    Génère un fichier CSV formaté pour la déclaration IPRES/CSS Sénégal.
    Format type : Matricule, Nom, Prénom, NIN, Salaire Brut, Assiette IPRES, Cotisation.
    """
    
    # Création de la réponse HTTP avec le type MIME approprié
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="declaration_ipres_{period_name.replace(" ", "_")}.csv"'

    writer = csv.writer(response, delimiter=';')
    
    # En-tête du fichier (Colonnes standards demandées par les institutions)
    writer.writerow([
        'Matricule', 'NIN', 'Nom', 'Prenom', 
        'Salaire_Brut', 'Assiette_IPRES_RG', 'Part_Salariale_RG', 
        'Assiette_CSS', 'Periode'
    ])

    for employee in employees_queryset:
        # On vérifie si l'employé a un contrat actif
        if hasattr(employee, 'contract'):
            contract = employee.contract
            calculator = PayrollCalculator(contract)
            data = calculator.get_pay_slip_data()
            
            # Calcul de l'assiette CSS (Plafonnée à 63 000 FCFA au Sénégal pour les prestations familiales)
            assiette_css = min(data['gross_taxable'], Decimal('63000'))
            
            # Écriture de la ligne
            writer.writerow([
                employee.registration_number,
                employee.nin,
                employee.last_name.upper(),
                employee.first_name,
                data['gross_taxable'],
                min(data['gross_taxable'], Decimal('256000')), # Plafond RG
                data['ipres_employee'],
                assiette_css,
                period_name
            ])

    return response

import csv
from django.http import HttpResponse

def generate_bank_transfer_file(payroll_period):
    """Génère le fichier de virement pour une période clôturée"""
    
    response = HttpResponse(content_type='text/csv')
    filename = f"virements_{payroll_period.company.name}_{payroll_period.month}_{payroll_period.year}.csv"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response, delimiter=';')
    
    # En-tête standard (Nom, Prénom, Banque, RIB, Montant)
    writer.writerow(['Nom', 'Prenom', 'Banque', 'RIB Complet', 'Montant NET (FCFA)', 'Motif'])

    # On récupère les bulletins archivés de la période
    payslips = payroll_period.payslips.all()

    for ps in payslips:
        emp = ps.employee
        rib = f"{emp.bank_code}{emp.branch_code}{emp.account_number}{emp.rib_key}"
        
        writer.writerow([
            emp.last_name.upper(),
            emp.first_name,
            emp.bank_name,
            rib,
            ps.net_to_pay,
            f"SALAIRE {payroll_period.month}/{payroll_period.year}"
        ])

    return response

