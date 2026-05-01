import datetime
from django.db import models
from django.core.validators import MinValueValidator
from companies.models import Company

class Employee(models.Model):
    # Le matricule sera généré automatiquement
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='employees', verbose_name="Entreprise")
    registration_number = models.CharField("Matricule", max_length=20, unique=True, editable=False)
    first_name = models.CharField("Prénom", max_length=100)
    last_name = models.CharField("Nom", max_length=100)
    email = models.EmailField("Email", blank=True, null=True)
    phone = models.CharField("Téléphone", max_length=20)
    nin = models.CharField("NIN", max_length=20, unique=True)
    address = models.TextField("Adresse")
    is_active = models.BooleanField("Est actif", default=True)
    
    bank_name = models.CharField("Nom de la banque", max_length=100, blank=True, null=True)
    bank_code = models.CharField("Code Banque", max_length=5, blank=True, null=True)
    branch_code = models.CharField("Code Guichet", max_length=5, blank=True, null=True)
    account_number = models.CharField("Numéro de compte", max_length=12, blank=True, null=True)
    rib_key = models.CharField("Clé RIB", max_length=2, blank=True, null=True)

    marital_status = models.CharField("État civil", max_length=20, choices=[
        ('celibataire', 'Célibataire'),
        ('marie', 'Marié'),
        ('veuf', 'Veuf'),
        ('divorce', 'Divorcé')
    ])
    children_count = models.PositiveIntegerField("Nombre d'enfants", default=0)

    def save(self, *args, **kwargs):
        # Logique de génération du matricule au premier enregistrement
        if not self.registration_number:
            year = datetime.datetime.now().year
            last_emp = Employee.objects.all().order_by('id').last()
            if not last_emp:
                new_id = 1
            else:
                new_id = last_emp.id + 1
            self.registration_number = f"EMP-{year}-{new_id:04d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.registration_number} - {self.last_name}"

class AdaptedDepartment(models.Model):
    """Département adapté personnel pour un employé"""
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name='adapted_department', verbose_name="Employé")
    name = models.CharField("Nom du département adapté", max_length=100)
    description = models.TextField("Description", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.employee.last_name} - {self.name}"

class Contract(models.Model):
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name='contract', verbose_name="Employé")
    department = models.ForeignKey('companies.Department', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Département")
    adapted_department = models.ForeignKey('AdaptedDepartment', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Département adapté")
    job_title = models.CharField("Poste / Fonction", max_length=255)
    start_date = models.DateField("Date de début")
    end_date = models.DateField("Date de fin", null=True, blank=True)
    contract_type = models.CharField("Type de contrat", max_length=10, choices=[('CDI', 'CDI'), ('CDD', 'CDD'), ('STAGE', 'Stage')])
    
    base_salary = models.DecimalField("Salaire de base", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    transport_allowance = models.DecimalField("Indemnité de transport", max_digits=10, decimal_places=2, default=0)
    housing_allowance = models.DecimalField("Indemnité de logement", max_digits=10, decimal_places=2, default=0)
    other_allowances = models.DecimalField("Autres indemnités", max_digits=10, decimal_places=2, default=0)

    has_ipres_rg = models.BooleanField("Cotisation IPRES RG", default=True)
    has_ipres_rcc = models.BooleanField("Cotisation IPRES RCC", default=False)

class Loan(models.Model):
    """Prêts et Avances sur salaire"""
    TYPE_CHOICES = [('AVANCE', 'Acompte/Avance'), ('PRET', 'Prêt Scolaire/Social')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='loans', verbose_name="Employé")
    amount = models.DecimalField("Montant total", max_digits=10, decimal_places=0) 
    monthly_repayment = models.DecimalField("Retenue mensuelle", max_digits=10, decimal_places=0) 
    remaining_balance = models.DecimalField("Solde restant", max_digits=10, decimal_places=0)
    is_active = models.BooleanField("Est actif", default=True)
    date_granted = models.DateField("Date d'octroi", auto_now_add=True)

    def __str__(self):
        return f"{self.employee.last_name} ({self.remaining_balance} FCFA)"

class Attendance(models.Model):
    """Suivi des absences pour impact sur la paie"""
    TYPE_CHOICES = [('ABSENCE_NJ', 'Absence Non Justifiée'), ('MALADIE', 'Maladie'), ('CONGE', 'Congé Payé')]
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='attendances', verbose_name="Employé")
    type_absence = models.CharField("Type d'absence", max_length=20, choices=TYPE_CHOICES)
    start_date = models.DateField("Date de début")
    end_date = models.DateField("Date de fin")
    days_count = models.PositiveIntegerField("Nombre de jours") 
    is_deductible = models.BooleanField("Retenue sur salaire", default=True) 
    reason = models.TextField("Motif / Commentaire", null=True, blank=True)
    justification_file = models.FileField("Justificatif", upload_to='absences/', null=True, blank=True)

    def __str__(self):
        return f"{self.employee.last_name} - {self.type_absence} ({self.days_count}j)"

class LeaveRequest(models.Model):
    """Demandes de congés (workflow)"""
    STATUS_CHOICES = [
        ('PENDING', 'En attente'),
        ('PENDING_MANAGER', 'En attente validation manager'),
        ('PENDING_RH', 'En attente validation RH'),
        ('APPROVED', 'Approuvé'),
        ('REJECTED', 'Refusé'),
        ('CANCELLED', 'Annulé'),
    ]
    LEAVE_TYPE_CHOICES = [
        ('ANNUAL', 'Congé Annuel'),
        ('SICK', 'Congé Maladie'),
        ('MATERNITY', 'Maternité'),
        ('PATERNITY', 'Paternité'),
        ('EXCEPTIONAL', 'Congé Exceptionnel'),
    ]
    
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='leave_requests', verbose_name="Employé")
    leave_type = models.CharField("Type de congé", max_length=20, choices=LEAVE_TYPE_CHOICES)
    start_date = models.DateField("Date de début")
    end_date = models.DateField("Date de fin")
    days_requested = models.DecimalField("Jours demandés", max_digits=4, decimal_places=1)
    status = models.CharField("Statut", max_length=20, choices=STATUS_CHOICES, default='PENDING')
    reason = models.TextField("Motif", blank=True, null=True)
    
    # Workflow fields
    manager_approved = models.BooleanField("Validation Manager", null=True, blank=True)
    manager_approved_by = models.CharField("Validé par (manager)", max_length=100, blank=True, null=True)
    manager_approved_date = models.DateTimeField("Date validation manager", null=True, blank=True)
    manager_comment = models.TextField("Commentaire manager", blank=True, null=True)
    
    rh_approved = models.BooleanField("Validation RH", null=True, blank=True)
    rh_approved_by = models.CharField("Validé par (RH)", max_length=100, blank=True, null=True)
    rh_approved_date = models.DateTimeField("Date validation RH", null=True, blank=True)
    rh_comment = models.TextField("Commentaire RH", blank=True, null=True)
    
    # Rejection reason
    rejection_reason = models.TextField("Motif de rejet", blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee.last_name} - {self.get_leave_type_display()} ({self.status})"

class LeaveBalance(models.Model):
    """Compteur de congés par employé"""
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name='leave_balance', verbose_name="Employé")
    accrued_days = models.DecimalField("Jours acquis", max_digits=5, decimal_places=2, default=0)
    used_days = models.DecimalField("Jours utilisés", max_digits=5, decimal_places=2, default=0)
    remaining_days = models.DecimalField("Jours restants", max_digits=5, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.employee.last_name}: {self.remaining_days} jours"

class Overtime(models.Model):
    """Suivi des heures supplémentaires par taux"""
    RATE_CHOICES = [
        (1.15, '15% (41h à 48h)'),
        (1.40, '40% (au-delà 48h)'),
        (1.60, '60% (Nuit)'),
        (2.00, '100% (Dimanche/Férié)'),
    ]
    
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='overtimes', verbose_name="Employé")
    hours_count = models.DecimalField("Nombre d'heures", max_digits=5, decimal_places=2) 
    rate = models.FloatField("Taux de majoration", choices=RATE_CHOICES)
    date_performed = models.DateField("Date effectuée")
    is_paid = models.BooleanField("Est payé", default=False) 

    def __str__(self):
        return f"{self.employee.last_name} - {self.hours_count}h"

class Termination(models.Model):
    REASON_CHOICES = [
        ('LICENCIEMENT', 'Licenciement'),
        ('DEMISSION', 'Démission'),
        ('RETRAITE', 'Départ à la Retraite'),
        ('FIN_CDD', 'Fin de CDD (Prime de précarité)')
    ]
    
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, verbose_name="Employé")
    end_date = models.DateField("Date de fin")
    reason = models.CharField("Motif", max_length=20, choices=REASON_CHOICES)
    last_12_months_average = models.DecimalField("Moyenne SMM 12 mois", max_digits=12, decimal_places=2)


class PayrollPeriod(models.Model):
    """Gère un mois de paie spécifique pour une entreprise"""
    company = models.ForeignKey(Company, on_delete=models.CASCADE, verbose_name="Entreprise")
    month = models.PositiveIntegerField("Mois") 
    year = models.PositiveIntegerField("Année")
    is_closed = models.BooleanField("Est clôturé", default=False) 
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('company', 'month', 'year')
        verbose_name = "Période de paie"

    def __str__(self):
        return f"{self.month}/{self.year} - {self.company.name}"

class Payslip(models.Model):
    """Archive un bulletin de paie calculé"""
    period = models.ForeignKey(PayrollPeriod, on_delete=models.CASCADE, related_name='payslips', verbose_name="Période")
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, verbose_name="Employé")
    
    gross_taxable = models.DecimalField("Salaire Brut Imposable", max_digits=12, decimal_places=2)
    net_to_pay = models.DecimalField("Net à payer", max_digits=12, decimal_places=2)
    pdf_file = models.FileField("Fichier PDF", upload_to='payslips/', null=True, blank=True)
    
    data_json = models.JSONField("Données détaillées")
