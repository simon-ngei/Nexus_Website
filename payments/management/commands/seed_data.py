"""Create the membership plans (and a demo employer + jobs) if they do not exist.

Usage:  python manage.py seed_data
"""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import JobPost
from payments.models import Plan


PLANS = [
    {
        'name': 'Explorer',
        'audience': 'professional',
        'tagline': 'For people starting their journey.',
        'cta_text': 'Get started',
        'price_monthly': 9,
        'price_yearly': 90,
        'features': 'Community access\nMember directory\nLearning opportunities',
        'is_popular': False,
    },
    {
        'name': 'Professional',
        'audience': 'professional',
        'tagline': 'For career and professional growth.',
        'cta_text': 'Choose Professional',
        'price_monthly': 29,
        'price_yearly': 290,
        'features': 'Everything in Explorer\nMembers-only job access\nMentorship opportunities\nMasterclass library',
        'is_popular': True,
    },
    {
        'name': 'Employer',
        'audience': 'employer',
        'tagline': 'For businesses looking for talent.',
        'cta_text': 'Start hiring',
        'price_monthly': 99,
        'price_yearly': 990,
        'features': 'Everything in Professional\nJob posting access\nTalent discovery\nCompany profile',
        'is_popular': False,
    },
]

DEMO_JOBS = [
    ('Senior Django Developer', 'Technology', 'Nairobi, Kenya', 'full-time',
     'Build and scale the Nexus platform using Django, PostgreSQL and modern web standards.',
     '3+ years with Django\nExperience with payment integrations (M-Pesa Daraja is a plus)'),
    ('Digital Marketing Manager', 'Business', 'Mombasa, Kenya', 'full-time',
     'Lead campaigns that grow our professional community across East Africa.',
     '2+ years in digital marketing\nExperience with community growth'),
    ('Product Designer', 'Technology', 'Remote', 'remote',
     'Design delightful experiences for professionals and employers on Nexus.',
     'Strong Figma skills\nA portfolio of shipped products'),
]


class Command(BaseCommand):
    help = 'Seed membership plans and demo content.'

    def handle(self, *args, **options):
        for data in PLANS:
            plan, created = Plan.objects.get_or_create(name=data['name'], defaults=data)
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created plan: {plan.name}'))
            else:
                for key, value in data.items():
                    setattr(plan, key, value)
                plan.save()
                self.stdout.write(f'Updated plan: {plan.name}')

        employer_user, created = User.objects.get_or_create(
            username='nexus_demo',
            defaults={'email': 'demo@nexus.co.ke', 'first_name': 'Nexus', 'last_name': 'Demo'},
        )
        if created:
            employer_user.set_password('DemoPass123!')
            employer_user.save()
            employer_user.profile.role = 'employer'
            employer_user.profile.company = 'Nexus Ltd'
            employer_user.profile.save()
            self.stdout.write(self.style.SUCCESS('Created demo employer: nexus_demo / DemoPass123!'))

        for title, category, location, job_type, description, requirements in DEMO_JOBS:
            job, created = JobPost.objects.get_or_create(
                title=title, employer=employer_user,
                defaults={
                    'category': category, 'location': location, 'job_type': job_type,
                    'description': description, 'requirements': requirements,
                },
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created job: {job.title}'))
