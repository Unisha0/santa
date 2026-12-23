from django.contrib import admin
from django.urls import include, path

admin.site.site_header = 'Secret Santa host'
admin.site.site_title = 'Secret Santa host'
admin.site.index_title = 'Names and the draw'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('game.urls')),
]
