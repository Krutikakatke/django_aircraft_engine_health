from django.shortcuts import render
from core.utils import analyze_telemetry

def upload_predict(request):
    context = {}

    if request.method == 'POST' and request.FILES.get('file'):
        file = request.FILES['file']
        try:
            context = analyze_telemetry(file)
        except Exception as exc:
            context = {"error": str(exc)}

    return render(request, 'core/dashboard.html', context)
