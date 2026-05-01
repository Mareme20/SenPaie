from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import RegisterCompanySerializer

from django.contrib import messages

def register_view(request):
    if request.method == 'POST':
        serializer = RegisterCompanySerializer(data=request.POST)
        if serializer.is_valid():
            serializer.save()
            messages.success(request, "Compte créé avec succès ! Connectez-vous.")
            return redirect('login')
        else:
            return render(request, 'auth/register.html', {'errors': serializer.errors})
    return render(request, 'auth/register.html')

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        return render(request, 'auth/login.html', {'error': 'Identifiants invalides'})
    return render(request, 'auth/login.html')

class RegisterCompanyView(APIView):
    def post(self, request):
        serializer = RegisterCompanySerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'message': 'Compte créé !'}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

