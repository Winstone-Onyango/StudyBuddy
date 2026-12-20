from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.contrib.auth import authenticate, login, logout
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import get_object_or_404
from .models import Room, Topic, Message, User
from .forms import RoomForm, UserForm, MyUserCreationForm
# Create your views here.

# rooms = [
#     {'id': 1, 'name': 'lets learn python'},
#     {'id': 2, 'name': 'Design with me'},
#     {'id': 3, 'name': 'Frontend developers'},
# ]

def loginPage(request):
    page = 'login'
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == "POST":
        email = request.POST.get('email').lower()
        password = request.POST.get('password')

        try:
            user = User.objects.get(email=email)
        except:
            messages.error(request, 'User does not exist')

        user = authenticate(request, email=email, password=password)

        if user is not None:
            login(request, user)
            return redirect('home')

        else:
            messages.error(request, 'Username or password does not exist')

            
    context = {'page': page}
    return render(request, 'base/login_register.html', context) 

def logoutUser(request):
   logout(request)
   return redirect('home') 

def registerPage(request):
    form = MyUserCreationForm()

    if request.method == "POST":
        form = MyUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.username = user.username.lower()
            user.save()
            login(request, user)
            return redirect('home')

        else:
            messages.error(request, 'An error occurred during registration')


    return render(request, 'base/login_register.html', {'form': form})

def home(request):
    if not request.user.is_authenticated:
        return render(request, 'base/landing.html')

    q = request.GET.get('q') if request.GET.get('q') != None else ''

    rooms = Room.objects.filter(
        Q(topic__name__icontains=q) |
        Q(name__icontains=q) |
        Q(description__icontains=q)
        )
    
    topics = Topic.objects.all()[0:5]
    room_count = rooms.count()
    room_messages = Message.objects.filter(Q(room__topic__name__icontains=q))

    context = {'rooms': rooms, 'topics': topics, 'room_count': room_count, 'room_messages': room_messages}
    return render(request, 'base/home.html', context)

def room(request, pk):
    room = Room.objects.get(id=pk)
    room_messages = room.message_set.select_related('user').exclude(
        id=room.pinned_message_id
    ).order_by('created', 'id')
    participants = room.participants.all()
    
    if request.method == "POST":
        body = (request.POST.get('body') or '').strip()
        if not request.user.is_authenticated:
            return redirect('login')
        if not body:
            messages.error(request, 'Write a message before sending it.')
            return redirect('room', pk=room.id)
        if len(body) > 3000:
            messages.error(request, 'Messages must be 3,000 characters or fewer.')
            return redirect('room', pk=room.id)
        message = Message.objects.create(
            user = request.user,
            room = room,
            body = body
        )
        room.participants.add(request.user)
        return redirect('room', pk=room.id)
        
    context = {'room': room, 'room_messages': room_messages, 'participants': participants} 
    return render(request,'base/room.html', context)

@login_required(login_url='login')
@require_POST
def pinMessage(request, room_pk, message_pk):
    room = get_object_or_404(Room, id=room_pk)
    if room.host != request.user:
        return HttpResponse('Only the room creator can pin messages.', status=403)

    message = Message.objects.filter(id=message_pk, room=room).first()
    if message is None:
        return HttpResponse('Message not found in this room.', status=404)

    if room.pinned_message_id == message.id:
        room.pinned_message = None
        messages.success(request, 'Pinned message removed.')
    else:
        room.pinned_message = message
        messages.success(request, 'Message pinned to the top of the room.')
    room.save(update_fields=['pinned_message', 'updated'])
    return redirect('room', pk=room.id)

def userProfile(request, pk):
    user = User.objects.get(id=pk)
    rooms = user.room_set.all()
    room_messages = user.message_set.all()
    topics = Topic.objects.all()
    context = {'user': user, 'rooms': rooms, 'room_messages': room_messages, 'topics': topics}
    return render (request, 'base/profile.html', context)

@login_required(login_url= 'login')
def createRoom(request):
    form = RoomForm()
    topics = Topic.objects.all()
    
    if request.method=='POST':
        topic_name = request.POST.get('topic')
        topic, created = Topic.objects.get_or_create(name=topic_name)
        Room.objects.create(
            host = request.user,
            topic = topic,
            name = request.POST.get('name'),
            description = request.POST.get('description')
        )
        
        return redirect('home')

    context = {'form': form, 'topics': topics}
    return render(request, 'base/room_form.html', context)

@login_required(login_url= 'login')
def updateRoom(request, pk):
    room  = Room.objects.get(id=pk)
    form = RoomForm(instance=room)
    topics = Topic.objects.all()

    if request.user != room.host:
        return HttpResponse("You are not allowed here!!")

    if request.method =='POST':
        topic_name = request.POST.get('topic')
        topic, created = Topic.objects.get_or_create(name=topic_name)
        room.name = request.POST.get('name')
        room.topic = topic
        room.description = request.POST.get('description')
        room.save()
        return redirect('home')

    context = {'form': form, 'topics': topics, 'room': room}
    return render(request, 'base/room_form.html', context)

@login_required(login_url= 'login')
def deleteRoom(request, pk):
    room = Room.objects.get(id=pk)

    if request.user != room.host:
            return HttpResponse("You are not allowed here!!")
    
    if request.method == 'POST':
        room.delete()
        return redirect('home') 

    return render(request, 'base/delete.html', {'obj': room}) 

@login_required(login_url= 'login')
def deleteMessage(request, pk):
    message = Message.objects.get(id=pk)
    next_url = request.POST.get('next') or request.GET.get('next') or reverse('home')
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = reverse('home')

    if request.user != message.user:
            return HttpResponse("You are not allowed here!!")
    
    if request.method == 'POST':
        message.delete()
        return redirect(next_url)
    return render(request, 'base/delete.html', {'obj': message, 'next_url': next_url, 'is_message': True})

@login_required(login_url= 'login')
def updateUser(request):
    user = request.user
    form = UserForm(instance=user)

    if request.method == "POST":
        form = UserForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            return redirect('user-profile', pk=user.id)
    return render(request, 'base/update-user.html', {'form': form})

def topicsPage(request):
    q = request.GET.get('q') if request.GET.get('q') != None else ''
    topics = Topic.objects.filter(name__icontains=q)
    return render(request, 'base/topics.html', {'topics': topics})

def activityPage(request):
    room_messages = Message.objects.all()
    return render(request, 'base/activity.html', {'room_messages': room_messages})


