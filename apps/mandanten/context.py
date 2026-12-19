from django.conf import settings


def plattform(request):
    return {"PLATTFORM_NAME": settings.PLATTFORM_NAME}
