from django.contrib import admin
from .models import Company, HRUser, Department

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'ninea', 'address')
    search_fields = ('name', 'ninea')

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'company')
    list_filter = ('company',)

@admin.register(HRUser)
class HRUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'company')
    list_filter = ('company',)
