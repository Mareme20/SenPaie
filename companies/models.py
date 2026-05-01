from django.db import models
from django.contrib.auth.models import User

class Company(models.Model):
    name = models.CharField(max_length=255)
    ninea = models.CharField(max_length=50, unique=True)
    num_employeur_ipres = models.CharField(max_length=50, blank=True)
    address = models.TextField()
    logo = models.ImageField(upload_to='logos/', null=True, blank=True)

    def __str__(self):
        return self.name

class Department(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='departments', verbose_name="Entreprise")
    name = models.CharField("Nom du département", max_length=100)

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class HRUser(models.Model):
    """Lien entre le compte utilisateur et son entreprise"""
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='hr_profiles')
