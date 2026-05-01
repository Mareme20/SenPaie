from decimal import Decimal
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.template.loader import get_template
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from xhtml2pdf import pisa
from rest_framework import viewsets, serializers
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Employee, Attendance, Payslip, Contract, Overtime, PayrollPeriod, LeaveRequest
from companies.models import Department
from .serializers import EmployeeSerializer
from .services import PayrollCalculator, close_payroll_period
from .utils import generate_ipres_csv
from .forms import EmployeeForm, ContractForm, AttendanceForm, OvertimeForm, PayrollPeriodForm, LeaveRequestForm, LeaveApprovalForm
from companies.forms import CompanyForm, DepartmentForm
import datetime
from datetime import date
from django.contrib import messages

import os
from django.conf import settings

def link_callback(uri, rel):
    """
    Convert HTML URIs to absolute system paths so xhtml2pdf can access those
    resources on disk
    """
    # use short variable names
    sUrl = settings.STATIC_URL      # Typically /static/
    sRoot = settings.STATIC_ROOT    # Typically /home/user/project/static/
    mUrl = settings.MEDIA_URL       # Typically /media/
    mRoot = settings.MEDIA_ROOT     # Typically /home/user/project/media/

    # convert URIs to absolute system paths
    if uri.startswith(mUrl):
        path = os.path.join(mRoot, uri.replace(mUrl, ""))
    elif uri.startswith(sUrl):
        path = os.path.join(sRoot, uri.replace(sUrl, ""))
    else:
        return uri

    # make sure that file exists
    if not os.path.isfile(path):
        raise Exception(
            'media URI must start with %s or %s' % (sUrl, mUrl)
        )
    return path

class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = '__all__'

@login_required
def dashboard_view(request):
    """Vue pour le tableau de bord UI avec données dynamiques"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Votre compte n'est pas lié à une entreprise. Veuillez passer par l'admin.")

    employees = Employee.objects.filter(company=user_company, is_active=True)
    count = employees.count()
    
    total_brut = Contract.objects.filter(employee__company=user_company, employee__is_active=True).aggregate(Sum('base_salary'))['base_salary__sum'] or 0
    
    recent_payslips = Payslip.objects.filter(period__company=user_company).select_related('employee').order_by('-period__year', '-period__month')[:5]

    # Récupérer les données des 6 derniers mois pour le graphique dynamique
    payroll_history = []
    today = date.today()
    for i in range(5, -1, -1):
        # Calculer le mois (i mois en arrière)
        month = today.month - i
        year = today.year
        while month <= 0:
            month += 12
            year -= 1
        
        # Rechercher les payslips pour ce mois
        month_payslips = Payslip.objects.filter(
            period__company=user_company,
            period__month=month,
            period__year=year,
            period__is_closed=True
        ).select_related('employee')
        
        total = sum(ps.net_to_pay for ps in month_payslips)
        payroll_history.append({
            'month': month,
            'year': year,
            'total': total
        })

    # Récupérer les données des départements pour le graphique dynamique
    departments_list = []
    all_departments = Department.objects.filter(company=user_company)
    colors = ['#0a3e6d', '#28a745', '#fd7e14', '#17a2b8', '#6f42c1', '#e83e8c']
    
    for idx, dept in enumerate(all_departments):
        emp_count = Employee.objects.filter(
            company=user_company,
            contract__department=dept,
            is_active=True
        ).count()
        
        if emp_count > 0:
            percentage = int((emp_count / count) * 100) if count > 0 else 0
            departments_list.append({
                'name': dept.name,
                'count': emp_count,
                'percentage': percentage,
                'color': colors[idx % len(colors)]
            })

    context = {
        'company_name': user_company.name,
        'stats': {
            'employees_count': count,
            'total_payroll': total_brut,
            'total_cost': total_brut * Decimal('1.2'), 
        },
        'recent_payslips': recent_payslips,
        'payroll_history': payroll_history,
        'departments': departments_list,
    }
    return render(request, 'dashboard.html', context)

def home_redirect_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')

@login_required
def payroll_summary_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Votre compte n'est pas lié à une entreprise.")

    payslips = Payslip.objects.filter(period__company=user_company).select_related('employee', 'period')
    
    # Calcul des statistiques globales
    stats = {
        'total_net': Decimal('0'),
        'total_brut': Decimal('0'),
        'total_ipres': Decimal('0'),
        'total_ir': Decimal('0'),
    }
    
    for ps in payslips:
        stats['total_net'] += ps.net_to_pay
        stats['total_brut'] += ps.gross_taxable
        stats['total_ipres'] += Decimal(str(ps.data_json.get('ipres_employee', 0)))
        stats['total_ir'] += Decimal(str(ps.data_json.get('ir_amount', 0)))

    return render(request, 'payroll/payroll_summary.html', {
        'payslips': payslips,
        'stats': stats
    })

@login_required
def payroll_generate_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = PayrollPeriodForm(request.POST)
        if form.is_valid():
            month = form.cleaned_data['month']
            year = form.cleaned_data['year']
            period, created = PayrollPeriod.objects.get_or_create(
                company=user_company, month=month, year=year
            )
            if not created and period.is_closed:
                messages.error(request, f"La paie de {month}/{year} est déjà clôturée.")
            else:
                success = close_payroll_period(period)
                if success:
                    messages.success(request, f"Paie de {month}/{year} générée avec succès.")
                    return redirect('payroll_summary')
                else:
                    messages.error(request, "Erreur lors de la génération.")
    else:
        today = datetime.date.today()
        form = PayrollPeriodForm(initial={'month': today.month, 'year': today.year})
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Générer une nouvelle paie mensuelle"
    })

@login_required
def attendance_list_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    attendances = Attendance.objects.filter(employee__company=user_company).select_related('employee')
    return render(request, 'employees/attendance_list.html', {'attendances': attendances})

@login_required
def attendance_create_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = AttendanceForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Absence enregistrée.")
            return redirect('attendance_list')
    else:
        form = AttendanceForm()
        form.fields['employee'].queryset = Employee.objects.filter(company=user_company)
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Enregistrer une absence"
    })

@login_required
def attendance_edit(request, id):
    attendance = get_object_or_404(Attendance, id=id)
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = AttendanceForm(request.POST, request.FILES, instance=attendance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Absence modifiée avec succès.')
            return redirect('attendance_list')
        else:
            messages.error(request, 'Erreur lors de la modification.')
    else:
        form = AttendanceForm(instance=attendance)
        form.fields['employee'].queryset = Employee.objects.filter(company=user_company)
        
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Modifier l'absence"
    })

@login_required
def attendance_delete(request, id):
    attendance = get_object_or_404(Attendance, id=id)
    if request.method == 'POST':
        attendance.delete()
        messages.success(request, 'Absence supprimée.')
        return redirect('attendance_list')
    return render(request, 'employees/attendance_confirm_delete.html', {'attendance': attendance})

@login_required
def overtime_list_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    overtimes = Overtime.objects.filter(employee__company=user_company).select_related('employee')
    
    stats = {
        'total_hours': overtimes.aggregate(Sum('hours_count'))['hours_count__sum'] or 0,
        'pending_count': overtimes.filter(is_paid=False).count(),
        'paid_count': overtimes.filter(is_paid=True).count(),
    }
    
    return render(request, 'employees/overtime_list.html', {
        'overtimes': overtimes,
        'stats': stats
    })

@login_required
def overtime_create_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = OvertimeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Heures supplémentaires enregistrées.")
            return redirect('overtime_list')
    else:
        form = OvertimeForm()
        form.fields['employee'].queryset = Employee.objects.filter(company=user_company)
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Enregistrer des heures supplémentaires"
    })

@login_required
def overtime_edit(request, id):
    overtime = get_object_or_404(Overtime, id=id)
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = OvertimeForm(request.POST, instance=overtime)
        if form.is_valid():
            form.save()
            messages.success(request, 'Heures supplémentaires modifiées.')
            return redirect('overtime_list')
    else:
        form = OvertimeForm(instance=overtime)
        form.fields['employee'].queryset = Employee.objects.filter(company=user_company)
        
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Modifier les heures supplémentaires"
    })

@login_required
def overtime_delete(request, id):
    overtime = get_object_or_404(Overtime, id=id)
    if request.method == 'POST':
        overtime.delete()
        messages.success(request, 'Heures supplémentaires supprimées.')
        return redirect('overtime_list')
    return render(request, 'employees/overtime_confirm_delete.html', {'overtime': overtime})

@login_required
def employee_create_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        employee_form = EmployeeForm(request.POST)
        contract_form = ContractForm(request.POST)
        if employee_form.is_valid() and contract_form.is_valid():
            employee = employee_form.save(commit=False)
            employee.company = user_company
            employee.save()
            contract = contract_form.save(commit=False)
            contract.employee = employee
            contract.save()
            messages.success(request, f"Employé {employee.last_name} ajouté avec succès.")
            return redirect('employee_list')
    else:
        employee_form = EmployeeForm()
        contract_form = ContractForm()
        contract_form.fields['department'].queryset = Department.objects.filter(company=user_company)
    
    return render(request, 'employees/employee_form.html', {
        'employee_form': employee_form,
        'contract_form': contract_form,
        'title': "Ajouter un employé"
    })

@login_required
def employee_update_view(request, pk):
    try:
        user_company = request.user.hruser.company
        employee = Employee.objects.get(pk=pk, company=user_company)
        contract = employee.contract
    except (AttributeError, Employee.DoesNotExist, Contract.DoesNotExist):
        return HttpResponse("Employé non trouvé ou profil non configuré.")

    if request.method == 'POST':
        employee_form = EmployeeForm(request.POST, instance=employee)
        contract_form = ContractForm(request.POST, instance=contract)
        if employee_form.is_valid() and contract_form.is_valid():
            employee_form.save()
            contract_form.save()
            messages.success(request, f"Employé {employee.last_name} mis à jour.")
            return redirect('employee_list')
    else:
        employee_form = EmployeeForm(instance=employee)
        contract_form = ContractForm(instance=contract)
        contract_form.fields['department'].queryset = Department.objects.filter(company=user_company)
    
    return render(request, 'employees/employee_form.html', {
        'employee_form': employee_form,
        'contract_form': contract_form,
        'title': f"Modifier {employee.first_name} {employee.last_name}"
    })

@login_required
def employee_list_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse(" Votre compte n'est pas lié à une entreprise.")
    
    # Filtre par département
    department_id = request.GET.get('department')
    employees = Employee.objects.filter(company=user_company).select_related('contract', 'contract__department')
    departments = Department.objects.filter(company=user_company)
    
    if department_id:
        employees = employees.filter(contract__department_id=department_id)
    
    # Statistiques
    total_salary = 0
    cdi_count = 0
    cdd_count = 0
    active_count = 0
    for emp in employees:
        if hasattr(emp, 'contract') and emp.contract.base_salary:
            total_salary += emp.contract.base_salary
            if emp.contract.contract_type == 'CDI':
                cdi_count += 1
            elif emp.contract.contract_type == 'CDD':
                cdd_count += 1
        if emp.is_active:
            active_count += 1
    
    return render(request, 'employees/employee_list.html', {
        'employees': employees,
        'departments': departments,
        'current_department': int(department_id) if department_id else None,
        'total_salary': total_salary,
        'cdi_count': cdi_count,
        'cdd_count': cdd_count,
        'active_count': active_count
    })

@login_required
def show_employee_view(request, pk):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Votre compte n'est pas lié à une entreprise.")

    try:
        employee = Employee.objects.select_related('contract', 'company').get(pk=pk, company=user_company)
    except Employee.DoesNotExist:
        return HttpResponse("Employé non trouvé.")

    seniority_years = 0
    if employee.contract and employee.contract.start_date:
        delta = date.today() - employee.contract.start_date
        seniority_years = delta.days // 365

    current_month = date.today().month
    current_year = date.today().year
    absences_count = Attendance.objects.filter(
        employee=employee,
        start_date__month=current_month,
        start_date__year=current_year
    ).count()

    overtime_hours = Overtime.objects.filter(
        employee=employee
    ).aggregate(Sum('hours_count'))['hours_count__sum'] or 0

    net_monthly = None
    if employee.contract:
        calc = PayrollCalculator(employee.contract)
        data = calc.get_pay_slip_data()
        net_monthly = int(data.get('net_to_pay', 0))

    recent_payslips = Payslip.objects.filter(
        employee=employee
    ).order_by('-period__year', '-period__month')[:5]

    context = {
        'employee': employee,
        'seniority_years': seniority_years,
        'absences_count': absences_count,
        'overtime_hours': overtime_hours,
        'net_monthly': net_monthly,
        'recent_payslips': recent_payslips
    }
    return render(request, 'employees/show_employee.html', context)

@login_required
def company_settings_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = CompanyForm(request.POST, request.FILES, instance=user_company)
        if form.is_valid():
            form.save()
            messages.success(request, "Paramètres enregistrés avec succès.")
            return redirect('company_settings')
    else:
        form = CompanyForm(instance=user_company)
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Paramètres de l'entreprise"
    })

@login_required
def department_list_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    departments = Department.objects.filter(company=user_company)
    return render(request, 'employees/department_list.html', {'departments': departments})

@login_required
def department_create_view(request):
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            department = form.save(commit=False)
            department.company = user_company
            department.save()
            messages.success(request, "Département ajouté.")
            return redirect('department_list')
    else:
        form = DepartmentForm()
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Ajouter un département"
    })

@login_required
def employee_toggle_status_view(request, pk):
    """Basculer le statut actif/inactif d'un employé"""
    try:
        user_company = request.user.hruser.company
        employee = Employee.objects.get(pk=pk, company=user_company)
    except (AttributeError, Employee.DoesNotExist):
        return HttpResponse("Employé non trouvé ou profil non configuré.")

    # Bascule le statut
    employee.is_active = not employee.is_active
    employee.save()
    
    if employee.is_active:
        messages.success(request, f"L'employé {employee.last_name} a été reactivé.")
    else:
        messages.success(request, f"L'employé {employee.last_name} a été désactivé.")
    
    return redirect('employee_list')

@login_required
def download_payslip_view(request, pk):
    import datetime
    import os
    try:
        user_company = request.user.hruser.company
        employee = Employee.objects.get(pk=pk, company=user_company)
    except (AttributeError, Employee.DoesNotExist):
        return HttpResponse("Employé non trouvé.")

    if not hasattr(employee, 'contract'):
        return HttpResponse("Cet employé n'a pas de contrat.")

    calc = PayrollCalculator(employee.contract)
    data = calc.get_pay_slip_data()
    today = datetime.date.today()
    # Format période en français
    months = ['', 'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
    period_str = f"{months[today.month]} {today.year}"

    # Calculer les déductions totales pour le résumé
    total_deductions = 0
    if data.get('ipres_employee'):
        total_deductions += float(data.get('ipres_employee', 0))
    if data.get('ipres_rcc'):
        total_deductions += float(data.get('ipres_rcc', 0))
    if data.get('ir_amount'):
        total_deductions += float(data.get('ir_amount', 0))
    if data.get('loan_deductions'):
        total_deductions += float(data.get('loan_deductions', 0))
    data['total_deductions'] = total_deductions

    # Logo de l'entreprise
    logo_url = None
    if employee.company.logo:
        logo_path = os.path.join(settings.MEDIA_ROOT, str(employee.company.logo))
        if os.path.exists(logo_path):
            logo_url = os.path.join(settings.MEDIA_URL, str(employee.company.logo))
    # Fallback: logo SenPaie
    if not logo_url:
        logo_url = os.path.join(settings.STATIC_URL, 'img', 'logo-senpaie.svg')

    # Utiliser le nouveau template PDF simplifié
    template = get_template('payroll/payslip_pdf.html')
    html = template.render({
        'employee': employee,
        'data': data,
        'period': period_str,
        'logo_url': logo_url
    })

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="bulletin_{employee.registration_number}.pdf"'
    pisa_status = pisa.CreatePDF(html, dest=response, link_callback=link_callback)
    if pisa_status.err: return HttpResponse(f'Erreur de génération PDF: {pisa_status.err}', status=500)
    return response

class EmployeeViewSet(viewsets.ModelViewSet):
    serializer_class = EmployeeSerializer
    def get_queryset(self):
        try:
            user_company = self.request.user.hruser.company
            return Employee.objects.filter(company=user_company).select_related('contract')
        except AttributeError: return Employee.objects.none()

    def perform_create(self, serializer):
        try:
            user_company = self.request.user.hruser.company
            serializer.save(company=user_company)
        except AttributeError: pass

    @action(detail=False, methods=['get'])
    def export_ipres(self, request):
        employees = self.get_queryset().filter(is_active=True)
        return generate_ipres_csv(employees)

    @action(detail=True, methods=['get'])
    def my_absences(self, request, pk=None):
        employee = self.get_object()
        absences = employee.attendances.all()
        serializer = AttendanceSerializer(absences, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def download_payslip(self, request, pk=None):
        employee = self.get_object()
        if not hasattr(employee, 'contract'): return Response({"error": "Cet employé n'a pas de contrat"}, status=400)
        calc = PayrollCalculator(employee.contract)
        data = calc.get_pay_slip_data()
        template = get_template('payroll/payslip.html')
        html = template.render({'employee': employee, 'data': data, 'period': 'Mars 2024'})
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="bulletin_{employee.registration_number}.pdf"'
        pisa_status = pisa.CreatePDF(html, dest=response, link_callback=link_callback)
        if pisa_status.err: return HttpResponse('Erreur de génération PDF', status=500)
        return response

class PayrollDashboardViewSet(viewsets.ViewSet):
    def list(self, request):
        try:
            user_company = request.user.hruser.company
        except AttributeError: return Response({"error": "Profil non trouvé"}, status=404)
        employees = Employee.objects.filter(company=user_company, is_active=True)
        totals = {"net": Decimal('0'), "brut": Decimal('0'), "patronal": Decimal('0'), "count": employees.count()}
        for emp in employees:
            if hasattr(emp, 'contract'):
                calc = PayrollCalculator(emp.contract)
                data = calc.get_pay_slip_data()
                totals["net"] += data['net_to_pay']
                totals["brut"] += data['gross_taxable']
                totals["patronal"] += data['employer_cost']['total_patronal']
        return Response({"entreprise": user_company.name, "periode": "Mars 2024", "statistiques": {"nombre_salaries": totals["count"], "masse_salariale_nette": totals["net"], "masse_salariale_brute": totals["brut"], "charges_patronales": totals["patronal"], "cout_total": totals["brut"] + totals["patronal"]}})

@login_required
def attendance_get(request, id):
    try:
        attendance = get_object_or_404(Attendance, id=id)
        data = {
            'id': attendance.id,
            'employee_id': attendance.employee.id,
            'type_absence': attendance.type_absence,
            'is_deductible': attendance.is_deductible,
            'start_date': attendance.start_date.strftime('%Y-%m-%d'),
            'end_date': attendance.end_date.strftime('%Y-%m-%d'),
            'reason': attendance.reason or '',
            'justification_file': attendance.justification_file.url if attendance.justification_file else None,
        }
        return JsonResponse(data)
    except Exception as e: return JsonResponse({'error': str(e)}, status=400)

# ============================================
# VUES RAPPORTS
# ============================================

from .reports import (
    generate_monthly_payroll_report,
    generate_employee_directory,
    generate_department_report,
    generate_annual_charges_report,
    generate_excel_report,
)

@login_required
def reports_list_view(request):
    """Liste des rapports disponibles"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    from companies.models import Department
    departments = Department.objects.filter(company=user_company)
    
    # Liste des mois pour le formulaire
    month_list = [
        {'value': 1, 'name': 'Janvier'},
        {'value': 2, 'name': 'Février'},
        {'value': 3, 'name': 'Mars'},
        {'value': 4, 'name': 'Avril'},
        {'value': 5, 'name': 'Mai'},
        {'value': 6, 'name': 'Juin'},
        {'value': 7, 'name': 'Juillet'},
        {'value': 8, 'name': 'Août'},
        {'value': 9, 'name': 'Septembre'},
        {'value': 10, 'name': 'Octobre'},
        {'value': 11, 'name': 'Novembre'},
        {'value': 12, 'name': 'Décembre'},
    ]
    
    current_month = datetime.date.today().month
    current_year = datetime.date.today().year
    
    return render(request, 'employees/reports_list.html', {
        'departments': departments,
        'months': month_list,
        'current_month': current_month,
        'current_year': current_year,
    })

@login_required
def report_monthly_payroll_view(request):
    """Rapport mensuel de paie PDF"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    month = int(request.GET.get('month', datetime.date.today().month))
    year = int(request.GET.get('year', datetime.date.today().year))
    department_id = request.GET.get('department')
    
    data = generate_monthly_payroll_report(user_company, month, year, department_id)
    
    # Générer PDF
    from .reports import render_pdf
    try:
        pdf_buffer = render_pdf('reports/monthly_payroll.html', data)
        response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
        filename = f"etat_paie_{user_company.name}_{month}_{year}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    except Exception as e:
        # Fallback: afficher HTML
        return render(request, 'reports/monthly_payroll.html', data)

@login_required
def report_directory_view(request):
    """Répertoire des employés CSV/Excel"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    include_inactive = request.GET.get('include_inactive') == 'on'
    data = generate_employee_directory(user_company, include_inactive)
    
    # Format demandé
    fmt = request.GET.get('format', 'csv')
    
    if fmt == 'pdf':
        from .reports import render_pdf
        try:
            pdf_buffer = render_pdf('reports/directory.html', data)
            response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
            filename = f"repertoire_employes_{user_company.name}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as e:
            return render(request, 'reports/directory.html', data)
    else:
        # CSV/Excel
        return generate_excel_report(user_company, 'directory')

@login_required
def report_departments_view(request):
    """État par département"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    fmt = request.GET.get('format', 'csv')
    data = generate_department_report(user_company)
    
    if fmt == 'pdf':
        from .reports import render_pdf
        try:
            pdf_buffer = render_pdf('reports/departments.html', data)
            response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
            filename = f"etat_departements_{user_company.name}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as e:
            return render(request, 'reports/departments.html', data)
    else:
        return generate_excel_report(user_company, 'departments')

@login_required
def report_annual_charges_view(request):
    """Rapport annuel des charges sociales"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    year = int(request.GET.get('year', datetime.date.today().year))
    fmt = request.GET.get('format', 'csv')
    data = generate_annual_charges_report(user_company, year)
    
    if fmt == 'pdf':
        from .reports import render_pdf
        try:
            pdf_buffer = render_pdf('reports/annual_charges.html', data)
            response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
            filename = f"charges_sociales_{user_company.name}_{year}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except Exception as e:
            return render(request, 'reports/annual_charges.html', data)
    else:
        return generate_excel_report(user_company, 'annual', year=year)

# ============================================
# VUES CONGÉS (WORKFLOW)
# ============================================

@login_required
def leave_list_view(request):
    """Liste des demandes de congés"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    # Filter by status
    status_filter = request.GET.get('status')
    leave_requests = LeaveRequest.objects.filter(employee__company=user_company).select_related('employee')
    
    if status_filter:
        leave_requests = leave_requests.filter(status=status_filter)
    
    # Statistics
    stats = {
        'pending': leave_requests.filter(status='PENDING').count(),
        'pending_manager': leave_requests.filter(status='PENDING_MANAGER').count(),
        'pending_rh': leave_requests.filter(status='PENDING_RH').count(),
        'approved': leave_requests.filter(status='APPROVED').count(),
        'rejected': leave_requests.filter(status='REJECTED').count(),
    }
    
    return render(request, 'employees/leave_list.html', {
        'leave_requests': leave_requests,
        'stats': stats,
        'status_filter': status_filter,
    })

@login_required
def leave_create_view(request):
    """Créer une demande de congé"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")

    if request.method == 'POST':
        form = LeaveRequestForm(request.POST, company=user_company)
        if form.is_valid():
            leave_request = form.save(commit=False)
            leave_request.status = 'PENDING'
            leave_request.save()
            messages.success(request, "Demande de congés enregistrée.")
            return redirect('leave_list')
    else:
        form = LeaveRequestForm(company=user_company)
    
    return render(request, 'employees/common_form.html', {
        'form': form,
        'title': "Demande de congés"
    })

@login_required
def leave_approve_view(request, pk):
    """Approuver ou rejeter une demande de congé"""
    leave_request = get_object_or_404(LeaveRequest, pk=pk)
    
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    # Check permission - can only approve if belongs to same company
    if leave_request.employee.company != user_company:
        return HttpResponse("Accès refusé.")
    
    if request.method == 'POST':
        action = request.POST.get('action')  # 'approve' or 'reject'
        comment = request.POST.get('comment', '')
        rejection_reason = request.POST.get('rejection_reason', '')
        
        current_time = datetime.datetime.now()
        username = request.user.username
        
        if action == 'approve':
            # Determine next step in workflow
            if leave_request.status == 'PENDING':
                # First approval (manager level)
                leave_request.manager_approved = True
                leave_request.manager_approved_by = username
                leave_request.manager_approved_date = current_time
                leave_request.manager_comment = comment
                leave_request.status = 'PENDING_MANAGER'
            elif leave_request.status == 'PENDING_MANAGER':
                # Second approval (RH level)
                leave_request.rh_approved = True
                leave_request.rh_approved_by = username
                leave_request.rh_approved_date = current_time
                leave_request.rh_comment = comment
                leave_request.status = 'APPROVED'
                # Update leave balance
                _update_leave_balance(leave_request)
            
            leave_request.save()
            messages.success(request, "Demande decongés approuvée.")
        
        elif action == 'reject':
            leave_request.status = 'REJECTED'
            leave_request.rejection_reason = rejection_reason
            leave_request.save()
            messages.warning(request, "Demande de congés refusée.")
        
        return redirect('leave_list')
    
    # Show approval form
    return render(request, 'employees/leave_approve.html', {
        'leave_request': leave_request,
    })

@login_required
def leave_detail_view(request, pk):
    """Détails d'une demande de congé"""
    leave_request = get_object_or_404(LeaveRequest, pk=pk)
    
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    if leave_request.employee.company != user_company:
        return HttpResponse("Accès refusé.")
    
    return render(request, 'employees/leave_detail.html', {
        'leave_request': leave_request,
    })

def _update_leave_balance(leave_request):
    """Met à jour le compteur de congés après approbation"""
    from .models import LeaveBalance
    
    employee = leave_request.employee
    
    # Calculate actual days from the leave request (including both start and end date)
    days = leave_request.days_requested
    
    # Get or create leave balance
    balance, created = LeaveBalance.objects.get_or_create(employee=employee)
    
    if created:
        # Initialize with default annual days (usually 18 days for Senegal)
        # Automatically calculate days from contract start date
        if hasattr(employee, 'contract') and employee.contract.start_date:
            # Calculate years of service
            from datetime import date
            years_of_service = (date.today() - employee.contract.start_date).days // 365
            # Accrued days = 18 days per year of service, up to 30 days max
            balance.accrued_days = min(years_of_service * 18, 30)
        else:
            balance.accrued_days = 18
        balance.used_days = 0
        balance.remaining_days = balance.accrued_days
    
    # Update used and remaining days
    balance.used_days += days
    balance.remaining_days = balance.accrued_days - balance.used_days
    balance.save()


def leave_balance_view(request):
    """Vue pour gérer les soldes de congés"""
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    # Get all employees with their leave balances
    employees = Employee.objects.filter(
        company=user_company, 
        is_active=True
    ).select_related('contract', 'leave_balance').order_by('last_name')
    
    # Calculate statistics
    total_accrued = 0
    total_used = 0
    total_remaining = 0
    employees_with_balance = []
    
    for emp in employees:
        if hasattr(emp, 'leave_balance') and emp.leave_balance:
            balance = emp.leave_balance
            total_accrued += balance.accrued_days
            total_used += balance.used_days
            total_remaining += balance.remaining_days
            # Calculate percentage used
            if balance.accrued_days > 0:
                balance.percent_used = int((balance.used_days / balance.accrued_days) * 100)
            else:
                balance.percent_used = 0
            employees_with_balance.append(emp)
        else:
            # Create default balance for employees without one
            from .models import LeaveBalance
            if hasattr(emp, 'contract') and emp.contract.start_date:
                from datetime import date
                years_of_service = (date.today() - emp.contract.start_date).days // 365
                accrued = min(years_of_service * 18, 30)
            else:
                accrued = 18
            
            balance = LeaveBalance.objects.create(
                employee=emp,
                accrued_days=accrued,
                used_days=0,
                remaining_days=accrued
            )
            balance.percent_used = 0
            total_accrued += accrued
            employees_with_balance.append(emp)
    
    stats = {
        'total_accrued': total_accrued,
        'total_used': total_used,
        'total_remaining': total_remaining,
        'employee_count': len(employees_with_balance),
        'average_remaining': total_remaining / len(employees_with_balance) if employees_with_balance else 0
    }
    
    return render(request, 'employees/leave_balance.html', {
        'employees': employees_with_balance,
        'stats': stats
    })


def leave_balance_update_view(request, pk):
    """Mettre à jour le solde de congés d'un employé"""
    leave_balance = get_object_or_404(LeaveBalance, pk=pk)
    
    try:
        user_company = request.user.hruser.company
    except AttributeError:
        return HttpResponse("Profil non configuré.")
    
    if leave_balance.employee.company != user_company:
        return HttpResponse("Accès refusé.")
    
    if request.method == 'POST':
        accrued = request.POST.get('accrued_days')
        used = request.POST.get('used_days')
        
        if accrued and used:
            leave_balance.accrued_days = Decimal(accrued)
            leave_balance.used_days = Decimal(used)
            leave_balance.remaining_days = leave_balance.accrued_days - leave_balance.used_days
            leave_balance.save()
            messages.success(request, f"Solde de {leave_balance.employee.last_name} mis à jour.")
    
    return redirect('leave_balance')
