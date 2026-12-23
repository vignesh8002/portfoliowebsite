"""Admin configuration: the owner's dashboard for all portfolio content."""

from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    Achievement,
    ActivityLog,
    Certification,
    ContactMessage,
    Education,
    Internship,
    Project,
    SiteProfile,
    Skill,
)

admin.site.site_header = 'Portfolio Admin'
admin.site.site_title = 'Portfolio Admin'
admin.site.index_title = 'Manage your portfolio'


@admin.register(SiteProfile)
class SiteProfileAdmin(admin.ModelAdmin):
    """The profile is a singleton: one editable page, no add/delete buttons."""

    fieldsets = (
        (
            'Identity',
            {
                'fields': ('name', 'headline', 'location', 'photo'),
                'description': 'Shown in the hero and header. The headline is also used as the page description.',
            },
        ),
        (
            'Hero & About',
            {
                'fields': ('intro', 'about', 'tagline', 'motto', 'chip_label', 'hero_badge_1', 'hero_badge_2', 'hero_badge_3', 'highlights', 'cta_title', 'cta_text'),
                'description': 'Intro is the short hero paragraph. About holds your background and direction. Blank hero fields fall back to defaults on the public site.',
            },
        ),
        (
            'Contact',
            {'fields': ('email', 'phone', 'github_url', 'linkedin_url', 'other_url_label', 'other_url')},
        ),
        (
            'Resume',
            {'fields': ('resume',), 'description': 'PDF or Word document offered as a download.'},
        ),
        (
            'SEO & Sharing',
            {
                'fields': ('seo_title', 'seo_description', 'og_title', 'og_description', 'og_image', 'favicon'),
                'description': 'Leave blank to use sensible defaults derived from the profile and content.',
            },
        ),
        ('Last updated', {'fields': ('updated_at',), 'classes': ('collapse',)}),
    )
    readonly_fields = ('updated_at',)

    def has_add_permission(self, request):
        return not SiteProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        profile = SiteProfile.load()
        return redirect(reverse('admin:portfolio_siteprofile_change', args=[profile.pk]))


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = (
        'thumbnail',
        'title',
        'category',
        'status',
        'is_featured',
        'is_published',
        'order',
        'date',
    )
    list_display_links = ('title',)
    list_editable = ('is_featured', 'is_published', 'order')
    list_filter = ('status', 'category', 'is_featured', 'is_published')
    search_fields = ('title', 'description', 'technologies')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Overview', {'fields': ('title', 'slug', 'category', 'status', 'date')}),
        ('Description', {'fields': ('description',)}),
        ('Media & technologies', {'fields': ('image', 'technologies')}),
        ('Links', {'fields': ('github_url', 'live_demo_url')}),
        (
            'Visibility & ordering',
            {
                'fields': ('is_featured', 'is_published', 'order'),
                'description': 'Featured projects are listed first. Lower order numbers appear before higher ones.',
            },
        ),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    @admin.display(description='Image')
    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" alt="" style="height:40px;width:64px;object-fit:cover;border-radius:4px;" />',
                obj.image.url,
            )
        return '—'


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'description', 'level', 'order')
    list_editable = ('category', 'level', 'order')
    list_filter = ('category',)
    search_fields = ('name', 'description')
    fieldsets = (
        ('Skill', {'fields': ('name', 'category')}),
        (
            'Details',
            {
                'fields': ('description', 'level', 'order'),
                'description': 'Level is optional (1-100). Leave it blank and the site shows only the skill name.',
            },
        ),
    )


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('degree', 'institution', 'start_date', 'end_date', 'order')
    list_editable = ('order',)
    search_fields = ('degree', 'institution')
    fieldsets = (
        ('Qualification', {'fields': ('degree', 'institution')}),
        ('Dates', {'fields': ('start_date', 'end_date'), 'description': 'Leave end date blank if ongoing.'}),
        ('Details', {'fields': ('description', 'order')}),
    )


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ('name', 'issuer', 'date', 'order')
    list_editable = ('order',)
    search_fields = ('name', 'issuer')
    fieldsets = (
        ('Certification', {'fields': ('name', 'issuer', 'date')}),
        ('Verification', {'fields': ('credential_url', 'certificate_file', 'description', 'order')}),
    )


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = ('role', 'organization', 'start_date', 'end_date', 'order')
    list_editable = ('order',)
    search_fields = ('role', 'organization', 'description')
    fieldsets = (
        ('Position', {'fields': ('role', 'organization')}),
        ('Dates', {'fields': ('start_date', 'end_date'), 'description': 'Leave end date blank if ongoing.'}),
        ('Details', {'fields': ('description', 'certificate_file', 'order')}),
    )


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title', 'date', 'order')
    list_editable = ('order',)
    search_fields = ('title', 'description')
    fieldsets = (
        ('Achievement', {'fields': ('title', 'date')}),
        ('Details', {'fields': ('description', 'certificate_file', 'order')}),
    )


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """Inbox for messages from the public contact form (read/mark-read)."""

    list_display = ('name', 'email', 'subject', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at')
    fieldsets = (
        ('Sender', {'fields': ('name', 'email')}),
        ('Message', {'fields': ('subject', 'message', 'created_at')}),
        ('Status', {'fields': ('is_read',)}),
    )

    def has_add_permission(self, request):
        return False


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    """Append-only dashboard audit trail (written by dashboard views)."""

    list_display = ('created_at', 'action', 'content_type', 'object_label', 'user')
    list_filter = ('action', 'content_type', 'created_at')
    search_fields = ('object_label', 'user__username')
    readonly_fields = ('user', 'action', 'content_type', 'object_id', 'object_label', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Use the same cache-throttled authentication form for /admin/login/ as for
# the custom dashboard login (temporary lockout after repeated failures).
# Django 5.2's AdminSite.login() builds its LoginView with
# ``authentication_form=self.login_form or AdminAuthenticationForm``, so the
# supported hook is the ``login_form`` attribute.
from django.contrib.admin.forms import AdminAuthenticationForm  # noqa: E402

from .forms import RateLimitedAuthenticationForm  # noqa: E402


class RateLimitedAdminAuthenticationForm(RateLimitedAuthenticationForm, AdminAuthenticationForm):
    """Admin login form: throttling + admin's staff/active confirmation."""


admin.site.login_form = RateLimitedAdminAuthenticationForm
