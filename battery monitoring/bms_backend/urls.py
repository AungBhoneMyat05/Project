"""
URL configuration for bms_backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from bms_core.views import frontend_page

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('bms_core.urls')),
    path('', frontend_page, {'filename': 'index.html'}, name='frontend-login'),
    path('index.html', frontend_page, {'filename': 'index.html'}),
    path('register.html', frontend_page, {'filename': 'register.html'}),
    path('dashboard.html', frontend_page, {'filename': 'dashboard.html'}),
    path('battery-types.html', frontend_page, {'filename': 'battery-types.html'}),
    path('style.css', frontend_page, {'filename': 'style.css'}),
    path('app.js', frontend_page, {'filename': 'app.js'}),
    path("api-auth/", include("rest_framework.urls")),
]
