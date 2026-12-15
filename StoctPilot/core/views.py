from django.shortcuts import render

# Create your views here.

from django.shortcuts import render


def home(request):
    return render(request, 'public/home.html')


def about(request):
    return render(request, 'public/about.html')


def features(request):
    return render(request, 'public/features.html')


def pricing(request):
    return render(request, 'public/pricing.html')


def contact(request):
    return render(request, 'public/contact.html')


def faq(request):
    return render(request, 'public/faq.html')


def privacy(request):
    return render(request, 'public/privacy.html')


def terms(request):
    return render(request, 'public/terms.html')
