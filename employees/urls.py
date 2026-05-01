from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import EmployeeViewSet
from .views import PayrollDashboardViewSet
from employees import views
from .views import (
    dashboard_view, payroll_summary_view, home_redirect_view,
    payroll_generate_view,
    employee_list_view, employee_create_view, employee_update_view, show_employee_view,
    attendance_list_view, attendance_create_view,
    overtime_list_view, overtime_create_view,
    company_settings_view, download_payslip_view, attendance_get, attendance_edit, attendance_delete,
    overtime_edit, overtime_delete,
    department_list_view, department_create_view,
    employee_toggle_status_view
)

router = DefaultRouter()
router.register(r'employees', EmployeeViewSet, basename='employee')
router.register(r'dashboard-api', PayrollDashboardViewSet, basename='dashboard-api')

urlpatterns = [
    path('', home_redirect_view, name='home'),
    path('api/', include(router.urls)),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('payroll-summary/', payroll_summary_view, name='payroll_summary'),
    path('payroll-generate/', payroll_generate_view, name='payroll_generate'),
    path('employees-ui/add/', employee_create_view, name='employee_add'),
    path('employees-ui/edit/<int:pk>/', employee_update_view, name='employee_edit'),
    path('employees-ui/<int:pk>/', show_employee_view, name='employee_detail'),
    path('employees-ui/', employee_list_view, name='employee_list'),
    path('attendances/', attendance_list_view, name='attendance_list'),
    path('attendances/add/', attendance_create_view, name='attendance_add'),
    path('overtimes/', overtime_list_view, name='overtime_list'),
    path('overtimes/add/', overtime_create_view, name='overtime_add'),
    path('overtime/<int:id>/edit/', views.overtime_edit, name='overtime_edit'),
    path('overtime/<int:id>/delete/', views.overtime_delete, name='overtime_delete'),
    path('settings/', company_settings_view, name='company_settings'),
path('departments/', department_list_view, name='department_list'),
    path('departments/add/', department_create_view, name='department_add'),
    path('employees/<int:pk>/toggle-status/', views.employee_toggle_status_view, name='employee_toggle_status'),
    path('payslip/<int:pk>/download/', download_payslip_view, name='payslip_download'),  
path('attendance/<int:id>/get/', views.attendance_get, name='attendance_get'),
    path('attendance/<int:id>/edit/', views.attendance_edit, name='attendance_edit'),
    path('attendance/<int:id>/delete/', views.attendance_delete, name='attendance_delete'),
    
# Rapports
    path('reports/', views.reports_list_view, name='reports_list'),
    path('reports/monthly/', views.report_monthly_payroll_view, name='report_monthly'),
    path('reports/directory/', views.report_directory_view, name='report_directory'),
    path('reports/departments/', views.report_departments_view, name='report_departments'),
    path('reports/annual/', views.report_annual_charges_view, name='report_annual'),
    
# Congés (Workflow)
    path('leaves/', views.leave_list_view, name='leave_list'),
    path('leaves/add/', views.leave_create_view, name='leave_add'),
    path('leaves/<int:pk>/', views.leave_detail_view, name='leave_detail'),
    path('leaves/<int:pk>/approve/', views.leave_approve_view, name='leave_approve'),
    path('leaves/balances/', views.leave_balance_view, name='leave_balance'),
    path('leaves/balances/<int:pk>/update/', views.leave_balance_update_view, name='leave_balance_update'),
]
