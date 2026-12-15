from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.forms import ProfileForm
from payments.models import Plan, Subscription

from .forms import ApplicationForm, JobForm
from .models import Application, Connection, JobPost
from django.http import FileResponse
from django.utils import timezone

def has_active_subscription(user, audience):
    return Subscription.objects.filter(
        user=user,
        plan__audience=audience,
        status=Subscription.Status.ACTIVE,
        ends_at__gt=timezone.now()
    ).exists()

def index(request):
    plans = Plan.objects.all()

    print("DEBUG: DATABASE PLAN COUNT:", plans.count())
    print("DEBUG: DATABASE PLANS:", list(
        plans.values("name", "audience")
    ))

    if request.user.is_authenticated:
        role = request.user.profile.role
        print("DEBUG: USER ROLE:", role)
        plans = plans.filter(audience=role)

    print("DEBUG: FINAL PLANS COUNT:", plans.count())

    return render(request, 'index.html', {'plans': plans})


def jobs(request):
    if not request.user.is_authenticated:
        messages.info(request, 'Please log in to view job opportunities.')
        return redirect('accounts:login')

    if not has_active_subscription(
        request.user,
        Plan.Audience.PROFESSIONAL
    ):
        messages.info(request, 'Please subscribe to a Professional plan to view opportunities.')
        return redirect('core:index')
    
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
    if not request.user.is_authenticated:
        messages.info(request, 'Please log in to view this opportunity.')
        return redirect('accounts:login')

    if request.user.profile.is_employer:
        messages.error(request, 'Job opportunities are available to professional accounts.')
        return redirect('core:dashboard')

    if not has_active_subscription(
        request.user,
        Plan.Audience.PROFESSIONAL
    ):
        messages.info(request, 'Please subscribe to view this opportunity.')
        return redirect('core:index')

    job = get_object_or_404(
        JobPost.objects.select_related('employer', 'employer__profile'),
        pk=pk,
        is_active=True
    )

    is_professional_member = Subscription.objects.filter(
        user=request.user,
        plan__name='Professional',
        status=Subscription.Status.ACTIVE,
        ends_at__gt=timezone.now()
    ).exists()

    has_applied = (request.user.is_authenticated and
                   Application.objects.filter(job=job, applicant=request.user).exists())
    form = ApplicationForm()
    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.info(request, 'Please log in to apply for this opportunity.')
            return redirect('accounts:login')

        is_professional_member = Subscription.objects.filter(
            user=request.user,
            plan__name='Professional',
            status=Subscription.Status.ACTIVE,
            ends_at__gt=timezone.now()
        ).exists()

        if not is_professional_member:
            messages.info(
                request,
                'Applying for opportunities requires a Professional membership. Please upgrade your plan.'
            )
            return redirect('core:index')

        form = ApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            application = form.save(commit=False)
            application.job = job
            application.applicant = request.user
            application.save()
            messages.success(request, f'Your application for "{job.title}" has been sent.')
            return redirect('core:job_detail', pk=job.pk)
    return render(request, 'core/job_detail.html', {
    'job': job,
    'form': form,
    'has_applied': has_applied,
    'is_professional_member': is_professional_member,
})


@login_required
def dashboard(request):
    profile = request.user.profile

    is_professional_member = Subscription.objects.filter(
        user=request.user,
        plan__name='Professional',
        status=Subscription.Status.ACTIVE,
        ends_at__gt=timezone.now()
    ).exists()

    applications = (
        request.user.applications.select_related('job')[:10]
        if is_professional_member else None
    )

    subscriptions = (
        Subscription.objects.filter(user=request.user)
        .select_related('plan')
        .order_by('-created_at')[:5]
    )

    posted_jobs = request.user.jobs.all()[:10] if profile.is_employer else None

    received = (
        Application.objects.filter(job__employer=request.user)[:10]
        if profile.is_employer else None
    )

    connections = (
        Connection.objects.filter(from_user=request.user).count()
        + Connection.objects.filter(to_user=request.user).count()
    )

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)

        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated.')
            return redirect('core:dashboard')
    else:
        form = ProfileForm(instance=profile)

    return render(request, 'core/dashboard.html', {
        'form': form,
        'applications': applications,
        'subscriptions': subscriptions,
        'posted_jobs': posted_jobs,
        'received': received,
        'connections': connections,
    })

@login_required
@require_POST
def update_application_status(request, pk):
    if not request.user.profile.is_employer:
        messages.error(request, 'Only employers can manage applications.')
        return redirect('core:dashboard')
    if not has_active_subscription(
        request.user,
        Plan.Audience.EMPLOYER
    ):
        messages.info(request, 'Please subscribe to manage applications.')
        return redirect('core:index')

    application = get_object_or_404(
        Application,
        pk=pk,
        job__employer=request.user
    )

    status = request.POST.get('status')

    if status not in [
        Application.Status.ACCEPTED,
        Application.Status.REJECTED,
    ]:
        messages.error(request, 'Invalid application status.')
        return redirect('core:dashboard')

    application.status = status
    application.save(update_fields=['status'])

    messages.success(
        request,
        f'Application successfully marked as {status}.'
    )

    return redirect('core:dashboard')

@login_required
def download_application_cv(request, pk):
    if not request.user.profile.is_employer:
        messages.error(request, 'Only employers can access applicant CVs.')
        return redirect('core:dashboard')

    if not has_active_subscription(
        request.user,
        Plan.Audience.EMPLOYER
    ):
        messages.info(request, 'Please subscribe to access applicant CVs.')
        return redirect('core:index')

    application = get_object_or_404(
        Application,
        pk=pk,
        job__employer=request.user
    )

    if not application.cv:
        messages.error(request, 'No CV was uploaded for this application.')
        return redirect('core:dashboard')

    return FileResponse(
        application.cv.open('rb'),
        as_attachment=True,
        filename=application.cv.name.split('/')[-1]
    )

@login_required
def post_job(request):
    if not request.user.profile.is_employer:
        messages.error(request, 'Only employer accounts can publish opportunities.')
        return redirect('core:dashboard')

    if not has_active_subscription(
        request.user,
        Plan.Audience.EMPLOYER
    ):
        messages.info(request, 'Please subscribe to an Employer plan before posting jobs.')
        return redirect('core:index')
    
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
