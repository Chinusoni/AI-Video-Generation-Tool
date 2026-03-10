from django.shortcuts import render, redirect
from .models import Video
from .utils import generate_video_pipeline, generate_delhi_hindi_video_pipeline

def home(request):
    videos = Video.objects.all().order_by('-created_at')
    return render(request, 'video_app/index.html', {'videos': videos})

def create_video(request):
    if request.method == 'POST':
        title, script, file_path = generate_video_pipeline()
        Video.objects.create(
            title=title,
            script=script,
            video_file=file_path,
            lang='en'
        )
    return redirect('home')   # always go back to homepage after generating

def create_hindi_video(request):
    if request.method == 'POST':
        title, script, file_path = generate_delhi_hindi_video_pipeline()
        Video.objects.create(
            title=title,
            script=script,
            video_file=file_path,
            lang='hi'
        )
    return redirect('home')