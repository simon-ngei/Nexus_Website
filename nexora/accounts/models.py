from django.conf import settings
from django.db import models


class Profile(models.Model):
    class Roles(models.TextChoices):
        PROFESSIONAL = 'professional', 'Professional'
        EMPLOYER = 'employer', 'Employer'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='profile')
    role = models.CharField(max_length=20, choices=Roles.choices,
                            default=Roles.PROFESSIONAL)
    title = models.CharField(max_length=120, blank=True)
    company = models.CharField(max_length=120, blank=True)
    location = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    @property
    def is_employer(self):
        return self.role == self.Roles.EMPLOYER
