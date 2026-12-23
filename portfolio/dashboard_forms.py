"""ModelForms for the staff dashboard content modules (Phase 2).

Validation is server-side: model field validators (file extensions), model
``clean()`` size checks, and ModelForm field validation all run before save.
"""

from django import forms

from .models import (
    Achievement,
    Certification,
    Education,
    Internship,
    Project,
    SiteProfile,
    Skill,
)

FILE_WIDGET = forms.ClearableFileInput(
    attrs={'accept': '.pdf,.jpg,.jpeg,.png', 'class': 'dashboard-file-input'}
)
IMAGE_WIDGET = forms.ClearableFileInput(
    attrs={'accept': 'image/*', 'class': 'dashboard-file-input'}
)


class CharTextarea(forms.Textarea):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('attrs', {})['rows'] = 4
        super().__init__(*args, **kwargs)


class EducationForm(forms.ModelForm):
    class Meta:
        model = Education
        fields = ('degree', 'institution', 'start_date', 'end_date', 'description', 'order')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'description': CharTextarea(attrs={'placeholder': 'Coursework, semester CGPAs (e.g. Semester 1 CGPA: 7.87)…'}),
        }
        help_texts = {
            'description': 'Include CGPA lines like “Semester 1 CGPA: 7.87” — they appear as chips on the public site.',
            'order': 'Lower numbers appear first.',
        }


class SkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ('name', 'category', 'description', 'level', 'order')
        widgets = {
            'description': CharTextarea(attrs={'rows': 3}),
            'level': forms.NumberInput(attrs={'min': 1, 'max': 100, 'placeholder': 'Optional, 1–100'}),
        }
        help_texts = {'level': 'Leave blank to show the skill without a proficiency meter.'}


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = (
            'title', 'slug', 'description', 'image', 'technologies', 'category',
            'status', 'date', 'github_url', 'live_demo_url', 'is_featured',
            'is_published', 'order',
        )
        widgets = {
            'description': CharTextarea(attrs={'rows': 6}),
            'image': IMAGE_WIDGET,
            'date': forms.DateInput(attrs={'type': 'date'}),
            'slug': forms.TextInput(attrs={'placeholder': 'Auto-generated from the title if left blank'}),
        }
        help_texts = {
            'image': 'PNG/JPG/WebP up to 5 MB. Clearing removes the image from the public site.',
            'technologies': 'Comma-separated, e.g. Python, Django, SQLite.',
            'order': 'Lower numbers appear first (featured projects always come first).',
        }


class CertificationForm(forms.ModelForm):
    class Meta:
        model = Certification
        fields = ('name', 'issuer', 'date', 'credential_url', 'description', 'certificate_file', 'order')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'description': CharTextarea(attrs={'rows': 4}),
            'certificate_file': FILE_WIDGET,
        }
        help_texts = {
            'certificate_file': 'PDF, JPG or PNG up to 5 MB. Visitors can view it from the site.',
        }


class InternshipForm(forms.ModelForm):
    class Meta:
        model = Internship
        fields = ('role', 'organization', 'start_date', 'end_date', 'description', 'certificate_file', 'order')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'description': CharTextarea(attrs={'rows': 5}),
            'certificate_file': FILE_WIDGET,
        }
        help_texts = {
            'end_date': 'Leave blank if this is ongoing (shown as “Present”).',
            'certificate_file': 'PDF, JPG or PNG up to 5 MB. Visitors can view it from the site.',
        }


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ('title', 'date', 'description', 'certificate_file', 'order')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'description': CharTextarea(attrs={'rows': 4}),
            'certificate_file': FILE_WIDGET,
        }
        help_texts = {
            'certificate_file': 'PDF, JPG or PNG up to 5 MB. Visitors can view it from the site.',
        }


def _validate_document_content(upload):
    """Magic-byte check: PDFs start with %PDF; DOCX files are ZIP archives."""
    name = upload.name.lower()
    header = upload.read(8)
    upload.seek(0)
    if name.endswith('.pdf'):
        return header.startswith(b'%PDF')
    if name.endswith('.docx'):
        return header[:2] == b'PK'
    return False


class ProfileForm(forms.ModelForm):
    """Dashboard profile form: identity, hero copy, photo, socials, resume."""

    class Meta:
        model = SiteProfile
        fields = (
            'name', 'headline', 'photo', 'intro', 'about', 'location',
            'tagline', 'motto', 'chip_label', 'hero_badge_1', 'hero_badge_2',
            'hero_badge_3', 'highlights', 'cta_title', 'cta_text',
            'email', 'phone', 'github_url', 'linkedin_url', 'other_url',
            'other_url_label', 'resume',
        )
        widgets = {
            'photo': forms.ClearableFileInput(
                attrs={'accept': '.jpg,.jpeg,.png,.webp', 'class': 'dashboard-file-input'}
            ),
            'resume': forms.ClearableFileInput(
                attrs={'accept': '.pdf,.docx', 'class': 'dashboard-file-input'}
            ),
            'intro': CharTextarea(attrs={'rows': 3}),
            'about': CharTextarea(attrs={'rows': 6}),
            'highlights': CharTextarea(attrs={'rows': 4, 'placeholder': 'One highlight per line…'}),
        }
        help_texts = {
            'photo': 'JPG, PNG or WebP up to 5 MB. Shown in the hero and About card.',
            'resume': 'PDF or DOCX up to 5 MB. Offered as the download on the public site.',
            'tagline': 'Leave blank for the default tagline.',
            'motto': 'Leave blank for the default motto.',
            'chip_label': 'Leave blank for “ECE”.',
        }

    def clean_resume(self):
        upload = self.cleaned_data.get('resume')
        if upload and not _validate_document_content(upload):
            raise forms.ValidationError(
                'This file does not look like a valid PDF or DOCX document. Please choose a real resume file.'
            )
        return upload


class SettingsForm(forms.ModelForm):
    """Dashboard website-settings form: SEO/social-sharing fields only."""

    class Meta:
        model = SiteProfile
        fields = ('seo_title', 'seo_description', 'og_title', 'og_description', 'og_image', 'favicon')
        widgets = {
            'seo_description': CharTextarea(attrs={'rows': 3, 'maxlength': 320}),
            'og_description': CharTextarea(attrs={'rows': 3, 'maxlength': 320}),
            'og_image': forms.ClearableFileInput(
                attrs={'accept': '.jpg,.jpeg,.png,.webp', 'class': 'dashboard-file-input'}
            ),
            'favicon': forms.ClearableFileInput(
                attrs={'accept': '.ico,.png', 'class': 'dashboard-file-input'}
            ),
        }
        help_texts = {
            'seo_title': 'Blank = name + headline (current default).',
            'seo_description': 'Blank = auto-generated from headline/intro.',
            'og_image': '1200×630 recommended, up to 5 MB.',
            'favicon': 'Blank = default site icon.',
        }
