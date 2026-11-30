try:
    from django.conf.urls import include, url  # Django<4.0
except ImportError:
    from django.urls import include
    from django.urls import re_path as url  # Django>=4.0
from jsonrpc.backend.django import api

urlpatterns = [
    url(r"", include(api.urls)),
    url(r"^prefix/", include(api.urls)),
]
