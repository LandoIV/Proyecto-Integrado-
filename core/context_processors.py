from django.conf import settings


def sgr(request):
    return {"SGR_VERSION": settings.SGR_VERSION}
