from django.contrib import admin
from .models import Employee, Contract, AdaptedDepartment

admin.site.register(Employee)
admin.site.register(Contract)
admin.site.register(AdaptedDepartment)
