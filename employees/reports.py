"""
Module de génération des rapports détaillés pour SenPaie
"""
import csv
import io
from datetime import datetime
from decimal import Decimal
from django.http import HttpResponse
from django.template.loader import get_template
from xhtml2pdf import pisa

from .models import Employee, Payslip, PayrollPeriod
from .services import PayrollCalculator


def generate_monthly_payroll_report(company, month, year, department_id=None):
    """
    Génère le rapport mensuel de paie complet en HTML pour PDF
    """
    # Récupérer la période
    try:
        period = PayrollPeriod.objects.get(company=company, month=month, year=year)
        payslips = Payslip.objects.filter(period=period).select_related('employee', 'employee__contract')
    except PayrollPeriod.DoesNotExist:
        payslips = Payslip.objects.none()
    
    # Filtre par département si spécifié
    employees = Employee.objects.filter(company=company, is_active=True)
    if department_id:
        employees = employees.filter(contract__department_id=department_id)
    
    # Calculer les données pour chaque employé
    employee_data = []
    totals = {
        'base_salary': Decimal('0'),
        'gross_taxable': Decimal('0'),
        'ipres': Decimal('0'),
        'ir': Decimal('0'),
        'net': Decimal('0'),
        'transport': Decimal('0'),
    }
    
    for emp in employees:
        if hasattr(emp, 'contract'):
            calc = PayrollCalculator(emp.contract)
            data = calc.get_pay_slip_data()
            
            row = {
                'registration_number': emp.registration_number,
                'name': f"{emp.last_name} {emp.first_name}",
                'job_title': emp.contract.job_title,
                'department': emp.contract.department.name if emp.contract.department else '-',
                'base_salary': data['base_salary'],
                'absence_deduction': data['absence_deduction'],
                'overtime': data['overtime_total'],
                'housing': emp.contract.housing_allowance,
                'other_allowances': emp.contract.other_allowances,
                'gross_taxable': data['gross_taxable'],
                'ipres_employee': data['ipres_employee'],
                'ir_amount': data['ir_amount'],
                'loan_deductions': data['loan_deductions'],
                'transport': data['transport'],
                'net_to_pay': data['net_to_pay'],
            }
            employee_data.append(row)
            
            # Accumuler les totaux
            totals['base_salary'] += data['base_salary']
            totals['gross_taxable'] += data['gross_taxable']
            totals['ipres'] += data['ipres_employee']
            totals['ir'] += data['ir_amount']
            totals['net'] += data['net_to_pay']
            totals['transport'] += data['transport']
    
    months = ['', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 
              'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
    period_str = f"{months[month]} {year}"
    
    return {
        'company': company,
        'period': period_str,
        'employees': employee_data,
        'totals': totals,
        'generated_date': datetime.now().strftime('%d/%m/%Y à %H:%M'),
    }


def generate_employee_directory(company, include_inactive=False):
    """
    Génère le répertoire des employés
    """
    employees = Employee.objects.filter(company=company)
    if not include_inactive:
        employees = employees.filter(is_active=True)
    
    employees = employees.select_related('contract', 'contract__department').order_by('last_name')
    
    employee_list = []
    for emp in employees:
        row = {
            'registration_number': emp.registration_number,
            'name': f"{emp.last_name} {emp.first_name}",
            'email': emp.email or '-',
            'phone': emp.phone,
            'nin': emp.nin,
            'job_title': emp.contract.job_title if hasattr(emp, 'contract') and emp.contract else '-',
            'department': emp.contract.department.name if hasattr(emp, 'contract') and emp.contract and emp.contract.department else '-',
            'start_date': emp.contract.start_date.strftime('%d/%m/%Y') if hasattr(emp, 'contract') and emp.contract and emp.contract.start_date else '-',
            'contract_type': emp.contract.get_contract_type_display() if hasattr(emp, 'contract') and emp.contract else '-',
            'is_active': 'Actif' if emp.is_active else 'Inactif',
        }
        employee_list.append(row)
    
    return {
        'company': company,
        'employees': employee_list,
        'generated_date': datetime.now().strftime('%d/%m/%Y à %H:%M'),
    }


def generate_department_report(company):
    """
    Génère l'état des effectifs par département
    """
    from companies.models import Department
    
    departments = Department.objects.filter(company=company)
    department_data = []
    grand_total = 0
    
    for dept in departments:
        employees = Employee.objects.filter(company=company, contract__department=dept, is_active=True)
        count = employees.count()
        
        # Calculer la masse salariale
        total_salary = Decimal('0')
        for emp in employees:
            if hasattr(emp, 'contract') and emp.contract.base_salary:
                calc = PayrollCalculator(emp.contract)
                data = calc.get_pay_slip_data()
                total_salary += data['net_to_pay']
        
        department_data.append({
            'name': dept.name,
            'count': count,
            'net_total': total_salary,
        })
        grand_total += count
    
    return {
        'company': company,
        'departments': department_data,
        'grand_total': grand_total,
        'generated_date': datetime.now().strftime('%d/%m/%Y à %H:%M'),
    }


def generate_annual_charges_report(company, year):
    """
    Génère le rapport annuel des charges sociales
    """
    periods = PayrollPeriod.objects.filter(company=company, year=year)
    
    monthly_data = []
    totals = {
        'ipres_employee': Decimal('0'),
        'ipres_patronal': Decimal('0'),
        'css_pf': Decimal('0'),
        'css_at': Decimal('0'),
        'cfce': Decimal('0'),
        'total_net': Decimal('0'),
    }
    
    months = ['', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 
              'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
    
    for period in periods:
        payslips = Payslip.objects.filter(period=period)
        
        month_ipres_e = Decimal('0')
        month_ipres_p = Decimal('0')
        month_css_pf = Decimal('0')
        month_css_at = Decimal('0')
        month_cfce = Decimal('0')
        month_net = Decimal('0')
        
        for ps in payslips:
            data = ps.data_json
            month_ipres_e += Decimal(str(data.get('ipres_employee', 0)))
            month_ipres_p += Decimal(str(data.get('employer_cost', {}).get('ipres_patronal', 0)))
            month_css_pf += Decimal(str(data.get('employer_cost', {}).get('css_pf', 0)))
            month_css_at += Decimal(str(data.get('employer_cost', {}).get('css_at', 0)))
            month_cfce += Decimal(str(data.get('employer_cost', {}).get('cfce', 0)))
            month_net += ps.net_to_pay
        
        monthly_data.append({
            'month': months[period.month],
            'ipres_employee': month_ipres_e,
            'ipres_patronal': month_ipres_p,
            'css_pf': month_css_pf,
            'css_at': month_css_at,
            'cfce': month_cfce,
            'total': month_ipres_e + month_ipres_p + month_css_pf + month_css_at + month_cfce,
            'net': month_net,
        })
        
        totals['ipres_employee'] += month_ipres_e
        totals['ipres_patronal'] += month_ipres_p
        totals['css_pf'] += month_css_pf
        totals['css_at'] += month_css_at
        totals['cfce'] += month_cfce
        totals['total_net'] += month_net
    
    return {
        'company': company,
        'year': year,
        'months': monthly_data,
        'totals': totals,
        'generated_date': datetime.now().strftime('%d/%m/%Y à %H:%M'),
    }


def render_pdf(template_name, context):
    """
    Rend un templateHTML en PDF
    """
    template = get_template(template_name)
    html = template.render(context)
    
    buffer = io.BytesIO()
    pisa_status = pisa.CreatePDF(html, dest=buffer)
    
    if pisa_status.err:
        raise Exception(f'Erreur PDF: {pisa_status.err}')
    
    buffer.seek(0)
    return buffer


def generate_csv_response(data, filename, headers):
    """
    Génère une réponse HTTP CSV
    """
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    writer = csv.writer(response)
    writer.writerow(headers)
    
    for row in data:
        writer.writerow(row)
    
    return response


def generate_excel_report(company, report_type, month=None, year=None, department_id=None):
    """
    Génère un rapport Excel (CSV formaté pour Excel)
    """
    if report_type == 'monthly':
        data = generate_monthly_payroll_report(company, month, year, department_id)
        filename = f"etat_paie_{company.name}_{month}_{year}.csv"
        headers = ['Matricule', 'Nom', 'Fonction', 'Département', 'Salaire Base', 'Absences', 
                  'Heures Sup', 'Indemnités', 'Brut Imposable', 'IPRES', 'IR', 'Transport', 'Net à Payer']
        
        rows = []
        for emp in data['employees']:
            rows.append([
                emp['registration_number'],
                emp['name'],
                emp['job_title'],
                emp['department'],
                emp['base_salary'],
                emp['absence_deduction'],
                emp['overtime'],
                emp['housing'] + emp['other_allowances'],
                emp['gross_taxable'],
                emp['ipres_employee'],
                emp['ir_amount'],
                emp['transport'],
                emp['net_to_pay'],
            ])
        
        # Ajouter ligne totaux
        rows.append(['', '', '', '', 'TOTAUX', data['totals']['base_salary'],
                  '', '', '', data['totals']['gross_taxable'],
                  data['totals']['ipres'], data['totals']['ir'], 
                  data['totals']['transport'], data['totals']['net']])
        
        return generate_csv_response(rows, filename, headers)
    
    elif report_type == 'directory':
        data = generate_employee_directory(company)
        filename = f"repertoire_employes_{company.name}.csv"
        headers = ['Matricule', 'Nom', 'Email', 'Téléphone', 'NIN', 
                  'Fonction', 'Département', 'Date Entrée', 'Type Contrat', 'Statut']
        
        rows = []
        for emp in data['employees']:
            rows.append([
                emp['registration_number'],
                emp['name'],
                emp['email'],
                emp['phone'],
                emp['nin'],
                emp['job_title'],
                emp['department'],
                emp['start_date'],
                emp['contract_type'],
                emp['is_active'],
            ])
        
        return generate_csv_response(rows, filename, headers)
    
    elif report_type == 'departments':
        data = generate_department_report(company)
        filename = f"etat_departements_{company.name}.csv"
        headers = ['Département', 'Effectif', 'Masse Nette']
        
        rows = []
        for dept in data['departments']:
            rows.append([dept['name'], dept['count'], dept['net_total']])
        
        rows.append(['TOTAL', data['grand_total'], ''])
        
        return generate_csv_response(rows, filename, headers)
    
    elif report_type == 'annual':
        data = generate_annual_charges_report(company, year)
        filename = f"charges_sociales_{company.name}_{year}.csv"
        headers = ['Mois', 'IPRES Salarié', 'IPRES Patronal', 'CSS PF', 'CSS AT', 'CFCE', 'Total Charges', 'Masse Nette']
        
        rows = []
        for month_data in data['months']:
            rows.append([
                month_data['month'],
                month_data['ipres_employee'],
                month_data['ipres_patronal'],
                month_data['css_pf'],
                month_data['css_at'],
                month_data['cfce'],
                month_data['total'],
                month_data['net'],
            ])
        
        rows.append([
            'TOTAL',
            data['totals']['ipres_employee'],
            data['totals']['ipres_patronal'],
            data['totals']['css_pf'],
            data['totals']['css_at'],
            data['totals']['cfce'],
            data['totals']['ipres_employee'] + data['totals']['ipres_patronal'] + data['totals']['css_pf'] + data['totals']['css_at'] + data['totals']['cfce'],
            data['totals']['total_net'],
        ])
        
        return generate_csv_response(rows, filename, headers)
    
    return None
