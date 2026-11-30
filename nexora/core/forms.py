from django import forms

from .models import Application, JobPost


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = Application
        fields = ('cover_letter', 'cv')
        widgets = {
            'cover_letter': forms.Textarea(attrs={
                'class': 'form-control', 'rows': 5,
                'placeholder': 'Tell the employer why you are a great fit...'}),
            'cv': forms.FileInput(attrs={'class': 'form-control'}),
        }


class JobForm(forms.ModelForm):
    class Meta:
        model = JobPost
        fields = ('title', 'category', 'location', 'job_type', 'description', 'requirements')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'location': forms.TextInput(attrs={'class': 'form-control'}),
            'job_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'requirements': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }
