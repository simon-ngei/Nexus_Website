
from django.contrib import messages
from django.contrib.auth import login, get_user_model
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render, get_object_or_404

from .forms import RegisterForm
from .models import Profile

def register(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome to Nexus! Your account is ready.')
            return redirect('core:dashboard')
    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


@login_required
def public_profile(request, user_id):
    User = get_user_model()
    profile_user = get_object_or_404(User, pk=user_id)

    profile = get_object_or_404
    profile = get_object_or_404(Profile, user=profile_user)

    return render(request, 'accounts/public_profile.html', {
        'profile_user': profile_user,
        'profile': profile,
    })