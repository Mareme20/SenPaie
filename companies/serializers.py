from rest_framework import serializers
from django.contrib.auth.models import User
from companies.models import Company, HRUser

class RegisterCompanySerializer(serializers.ModelSerializer):
    username = serializers.CharField(write_only=True)
    password = serializers.CharField(write_only=True)
    email = serializers.EmailField(write_only=True)

    class Meta:
        model = Company
        fields = ['name', 'ninea', 'address', 'username', 'password', 'email']

    def create(self, validated_data):
        user_data = {
            'username': validated_data.pop('username'),
            'email': validated_data.pop('email'),
            'password': validated_data.pop('password')
        }
        company = Company.objects.create(**validated_data)
        user = User.objects.create_user(**user_data)
        HRUser.objects.create(user=user, company=company)
        return company
