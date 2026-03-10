from django.urls import path
from video_app import views

urlpatterns = [
    path('',              views.home,                 name='home'),
    path('create/',       views.create_video,         name='create_video'),
    path('create/hindi/', views.create_hindi_video,   name='create_hindi_video'),
]