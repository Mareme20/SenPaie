# TODO: Completed - Parameters, PDF Download, and Logo

## Task Summary: 
"les parametres ne sont pas dans le sidebar" + "fais le telechargement du bulletin de salaire d un employe par pdf et met le logo dans le sidbar"

## Steps Completed:
1. [x] Add company settings view to edit company settings
2. [x] Add URL for the settings page  
3. [x] Add "Paramètres" link in the sidebar
4. [x] Add PDF download view for payslips
5. [x] Add download button in payslip table
6. [x] Add company logo in sidebar header

## Files Created/Edited:
- `companies/forms.py` - Created CompanyForm
- `employees/views.py` - Added company_settings_view, download_payslip_view
- `employees/urls.py` - Added settings/ and payslip/<int:pk>/download/ URLs
- `templates/base.html` - Added logo in sidebar, Paramètres link
- `employees/templates/payroll/payroll_summary.html` - Added PDF download button

## Features:
- ✅ Sidebar now shows company logo (or default icon if not set)
- ✅ Sidebar now includes "Paramètres" link to edit company settings
- ✅ PDF download button on payslip table to download employee payslips
- ✅ PDF generated on-the-fly using xhtml2pdf
