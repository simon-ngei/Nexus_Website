from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from accounts.forms import ProfileForm
from payments.models import Plan, Subscription

from .forms import ApplicationForm, JobForm
from .models import Application, Connection, JobPost


def index(request):
    return render(request, 'index.html', {'plans': Plan.objects.all()})


def jobs(request):
    queryset = JobPost.objects.filter(is_active=True).select_related('employer', 'employer__profile')
    q = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    if q:
        queryset = queryset.filter(title__icontains=q)
    if category:
        queryset = queryset.filter(category__icontains=category)
    paginator = Paginator(queryset, 9)
    page = paginator.get_page(request.GET.get('page', 1))
    categories = (JobPost.objects.filter(is_active=True)
                  .values_list('category', flat=True).distinct().order_by('category'))
    return render(request, 'core/jobs.html', {
        'page': page, 'categories': categories, 'q': q, 'category': category,
    })


def job_detail(request, pk):
    job = get_object_or_404(JobPost.objects.select_related('employer', 'employer__profile'), pk=pk, is_active=True)
    has_applied = (request.user.is_authenticated and
                   Application.objects.filter(job=job, applicant=request.user).exists())
    form = ApplicationForm()
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.info(request, 'Please log in to apply for this opportunity.')
            return redirect('accounts:login')
        form = ApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            application = form.save(commit=False)
            application.job = job
            application.applicant = request.user
            application.save()
            messages.success(request, f'Your application for "{job.title}" has been sent.')
            return redirect('core:job_detail', pk=job.pk)
    return render(request, 'core/job_detail.html', {'job': job, 'form': form, 'has_applied': has_applied})


@login_required
def dashboard(request):
    profile = request.user.profile
    applications = request.user.applications.select_related('job')[:10]
    subscriptions = (Subscription.objects.filter(user=request.user)
                     .select_related('plan').order_by('-created_at')[:5])
    posted_jobs = request.user.jobs.all()[:10] if profile.is_employer else None
    received = Application.objects.filter(job__employer=request.user)[:10] if profile.is_employer else None
    connections = (Connection.objects.filter(from_user=request.user).count() +
                   Connection.objects.filter(to_user=request.user).count())
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('core:dashboard')
    else:
        form = ProfileForm(instance=profile)
    return render(request, 'core/dashboard.html', {
        'form': form, 'applications': applications, 'subscriptions': subscriptions,
        'posted_jobs': posted_jobs, 'received': received, 'connections': connections,
    })


@login_required
def post_job(request):
    if not request.user.profile.is_employer:
        messages.error(request, 'Only employer accounts can publish opportunities.')
        return redirect('core:dashboard')
    form = JobForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        job = form.save(commit=False)
        job.employer = request.user
        job.save()
        messages.success(request, f'"{job.title}" published successfully.')
        return redirect('core:dashboard')
    return render(request, 'core/post_job.html', {'form': form})


def privacy(request):
    return render(request, 'core/privacy.html')


def terms(request):
    return render(request, 'core/terms.html')
