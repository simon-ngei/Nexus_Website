from django.contrib import admin

from .models import Application, Connection, JobPost


class ApplicationInline(admin.TabularInline):
    model = Application
    extra = 0


@admin.register(JobPost)
class JobPostAdmin(admin.ModelAdmin):
    list_display = ('title', 'employer', 'category', 'location', 'job_type', 'is_active', 'created_at')
    list_filter = ('job_type', 'category', 'is_active')
    search_fields = ('title', 'description')
    inlines = (ApplicationInline,)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('job', 'applicant', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('job__title', 'applicant__username')


@admin.register(Connection)
class ConnectionAdmin(admin.ModelAdmin):
    list_display = ('from_user', 'to_user', 'created_at')
