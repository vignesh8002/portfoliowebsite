"""Custom staff dashboard (Phase 1): overview statistics and message inbox.

Authentication: every page except the login view requires an active staff
account. Django Admin at /admin/ remains available as a backup.
"""

from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from .forms import RateLimitedAuthenticationForm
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


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Require an active staff account; everyone else is redirected or denied."""

    login_url = reverse_lazy('dashboard:login')

    def test_func(self):
        user = self.request.user
        return user.is_active and user.is_staff

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['dashboard_profile'] = SiteProfile.load()
        context['unread_messages_count'] = ContactMessage.objects.filter(is_read=False).count()
        return context


class DashboardLoginView(LoginView):
    """Dashboard sign-in; already-authenticated staff go straight to overview."""

    form_class = RateLimitedAuthenticationForm
    template_name = 'dashboard/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        return self.get_redirect_url() or reverse_lazy('dashboard:overview')


class DashboardLogoutView(LogoutView):
    """POST-only sign-out (Django 5.2 default), returning to the login page."""

    next_page = reverse_lazy('dashboard:login')


class OverviewView(StaffRequiredMixin, TemplateView):
    """At-a-glance counts (from the live database), recent activity, and a
    content-completeness checklist derived from the same records."""

    template_name = 'dashboard/overview.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = context['dashboard_profile']
        # Single evaluation reused for counts, missing-file checks and recents
        # (previously: two COUNT queries + a separate ordered SELECT).
        projects = list(Project.objects.all())
        certs = list(Certification.objects.all())
        internships = list(Internship.objects.all())
        achievements = list(Achievement.objects.all())

        def with_file(records):
            return sum(1 for record in records if record.certificate_file)

        def missing_file_names(records, label):
            return [f'{label}: {record}' for record in records if not record.certificate_file]

        missing_files = (
            missing_file_names(certs, 'Certification')
            + missing_file_names(internships, 'Internship')
            + missing_file_names(achievements, 'Achievement')
        )
        projects_without_image = [p.title for p in projects if not p.image]
        projects_without_links = [
            p.title for p in projects if not p.github_url and not p.live_demo_url
        ]
        unread = context['unread_messages_count']
        projects_published = sum(1 for p in projects if p.is_published)
        recent_projects = sorted(
            projects, key=lambda p: p.updated_at or p.created_at, reverse=True
        )[:5]

        context.update(
            {
                'stats': [
                    {'label': 'Projects', 'value': len(projects), 'hint': f'{projects_published} published'},
                    {'label': 'Skills', 'value': Skill.objects.count(), 'hint': 'across all categories'},
                    {'label': 'Education', 'value': Education.objects.count(), 'hint': 'records'},
                    {'label': 'Certifications', 'value': len(certs), 'hint': f'{with_file(certs)} with files'},
                    {'label': 'Internships', 'value': len(internships), 'hint': f'{with_file(internships)} with files'},
                    {'label': 'Achievements', 'value': len(achievements), 'hint': f'{with_file(achievements)} with files'},
                    {'label': 'Unread messages', 'value': unread, 'hint': f"{ContactMessage.objects.count()} total", 'highlight': unread > 0},
                    {'label': 'Resume', 'value': 'Uploaded' if profile.resume else 'Missing', 'hint': 'site profile'},
                ],
                'recent_projects': recent_projects,
                'recent_activity': ActivityLog.objects.select_related('user').order_by('-created_at')[:5],
                'recent_messages': ContactMessage.objects.order_by('-created_at')[:5],
                'profile_updated_at': profile.updated_at,
                'checklist': [
                    {
                        'label': 'Certificate files attached',
                        'ok': not missing_files,
                        'detail': 'All records have a viewable PDF/image.' if not missing_files else '; '.join(missing_files),
                    },
                    {
                        'label': 'Project images',
                        'ok': not projects_without_image,
                        'detail': 'Every project has an image.' if not projects_without_image else 'Missing image: ' + ', '.join(projects_without_image),
                    },
                    {
                        'label': 'Project links (GitHub or live demo)',
                        'ok': not projects_without_links,
                        'detail': 'Every project has at least one link.' if not projects_without_links else 'No links: ' + ', '.join(projects_without_links),
                    },
                    {
                        'label': 'Resume uploaded',
                        'ok': bool(profile.resume),
                        'detail': 'Visitors can download your resume.' if profile.resume else 'Add a resume file to the site profile.',
                    },
                    {
                        'label': 'Social links configured',
                        'ok': bool(profile.linkedin_url and profile.github_url),
                        'detail': 'LinkedIn and GitHub are set.' if (profile.linkedin_url and profile.github_url) else 'Set both LinkedIn and GitHub URLs on the profile.',
                    },
                    {
                        'label': 'Inbox clear',
                        'ok': unread == 0,
                        'detail': 'No unread messages.' if unread == 0 else f'{unread} unread message(s) waiting.',
                    },
                ],
            }
        )
        return context


class MessageListView(StaffRequiredMixin, ListView):
    """Contact-message inbox: unread first, newest first, searchable."""

    model = ContactMessage
    template_name = 'dashboard/messages_list.html'
    context_object_name = 'messages_list'
    paginate_by = 20

    def get_queryset(self):
        queryset = ContactMessage.objects.all().order_by('is_read', '-created_at')
        query = (self.request.GET.get('q') or '').strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(email__icontains=query)
                | Q(subject__icontains=query)
                | Q(message__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = (self.request.GET.get('q') or '').strip()
        return context


class MessageDetailView(StaffRequiredMixin, DetailView):
    """Single message; opening it marks it as read."""

    model = ContactMessage
    template_name = 'dashboard/messages_detail.html'
    context_object_name = 'message'

    def get_object(self, queryset=None):
        message = super().get_object(queryset)
        if not message.is_read:
            message.is_read = True
            message.save(update_fields=['is_read'])
        return message

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        message = context['message']
        from urllib.parse import quote

        subject = f"Re: {message.subject}" if message.subject else 'Re: Your message'
        context['reply_mailto'] = (
            f"mailto:{message.email}?subject={quote(subject)}&body={quote('')}"
        )
        return context


class MessageMarkReadView(StaffRequiredMixin, View):
    """POST-only toggle of a message's read flag (used from the inbox list)."""

    def post(self, request, pk):
        message = get_object_or_404(ContactMessage, pk=pk)
        message.is_read = not message.is_read
        message.save(update_fields=['is_read'])
        next_url = request.POST.get('next') or reverse_lazy('dashboard:message-list')
        return HttpResponseRedirect(next_url)


class MessageDeleteView(StaffRequiredMixin, DetailView):
    """Confirm-then-delete a message (POST). GET renders the confirmation
    page used when JavaScript is unavailable; the on-page dialog posts here too."""

    model = ContactMessage
    template_name = 'dashboard/messages_confirm_delete.html'
    context_object_name = 'message'
    success_url = reverse_lazy('dashboard:message-list')
    success_message = 'Message deleted.'

    def post(self, request, pk):
        message = get_object_or_404(ContactMessage, pk=pk)
        message_pk = message.pk
        message.delete()
        _log_activity(request, 'delete', 'ContactMessage', message_pk, f'Message #{message_pk}')
        from django.contrib import messages

        messages.success(request, self.success_message)
        return HttpResponseRedirect(self.success_url)


# ---------------------------------------------------------------------------
# Phase 2: content CRUD (Education, Skills, Projects, Certifications,
# Internships, Achievements)
# ---------------------------------------------------------------------------

from django.contrib import messages as django_messages  # noqa: E402
from django.contrib.messages.views import SuccessMessageMixin  # noqa: E402
from django.core.files.storage import default_storage  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.views.generic import CreateView, DeleteView, UpdateView  # noqa: E402

from .dashboard_forms import (  # noqa: E402
    AchievementForm,
    CertificationForm,
    EducationForm,
    InternshipForm,
    ProjectForm,
    SkillForm,
)

# Dashboard file fields per model (for safe physical-file cleanup).
FILE_FIELDS = {
    'Project': ['image'],
    'Certification': ['certificate_file'],
    'Internship': ['certificate_file'],
    'Achievement': ['certificate_file'],
    'SiteProfile': ['resume', 'photo', 'og_image', 'favicon'],
}
FILE_MODEL_CLASSES = {
    'Project': Project,
    'Certification': Certification,
    'Internship': Internship,
    'Achievement': Achievement,
    'SiteProfile': SiteProfile,
}


def _file_referenced_elsewhere(path, exclude_model_name=None, exclude_pk=None, exclude_field=None):
    """True when any record (other than the excluded field) references ``path``.

    Excluding a single field means other fields holding the same path — even
    on the same record, e.g. a profile photo reused as the OG image — still
    count as references and protect the file.
    """
    if not path:
        return False
    for model_name, field_names in FILE_FIELDS.items():
        model = FILE_MODEL_CLASSES[model_name]
        for field_name in field_names:
            queryset = model.objects.filter(**{f'{field_name}__exact': path})
            if (
                exclude_model_name == model_name
                and exclude_field == field_name
                and exclude_pk is not None
            ):
                queryset = queryset.exclude(pk=exclude_pk)
            if queryset.exists():
                return True
    return False


def _log_activity(request, action, content_type, object_id=None, object_label=''):
    """Append an ActivityLog row; never break the request on failure.

    Only metadata is stored (actor, action, model, ids/label) — never file
    contents, credentials, or message bodies.
    """
    try:
        user = request.user if getattr(request, 'user', None) and request.user.is_authenticated else None
        ActivityLog.objects.create(
            user=user,
            action=action,
            content_type=content_type,
            object_id=object_id,
            object_label=str(object_label)[:255],
        )
    except Exception:  # noqa: BLE001 - logging must never break the dashboard
        pass


def _log_object_activity(request, action, obj):
    _log_activity(request, action, type(obj).__name__, obj.pk, str(obj))


def cleanup_unreferenced_file(path, exclude_model_name=None, exclude_pk=None, exclude_field=None):
    """Delete a physical upload only when no remaining record references it.

    Shared files are never deleted. Any storage error is swallowed so a
    cleanup failure can never break the dashboard request that triggered it.
    """
    if not path:
        return
    try:
        if not _file_referenced_elsewhere(path, exclude_model_name, exclude_pk, exclude_field):
            if default_storage.exists(path):
                default_storage.delete(path)
    except Exception:  # noqa: BLE001 - cleanup must never break the request
        pass


def _file_label(upload):
    if not upload:
        return 'No file'
    return upload.name.rsplit('/', 1)[-1]


class FileCleanupMixin:
    """Capture the pre-edit file name; clean it up after a successful save
    only when the file was replaced or cleared (never on invalid forms)."""

    file_field_name = None

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if self.file_field_name:
            upload = getattr(obj, self.file_field_name, None)
            self._old_file_name = upload.name if upload else ''
        return obj

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.file_field_name:
            old_name = getattr(self, '_old_file_name', '')
            upload = getattr(self.object, self.file_field_name, None)
            new_name = upload.name if upload else ''
            if old_name and old_name != new_name:
                cleanup_unreferenced_file(
                    old_name,
                    exclude_model_name=type(self.object).__name__,
                    exclude_pk=self.object.pk,
                    exclude_field=self.file_field_name,
                )
        return response


class ContentListView(StaffRequiredMixin, ListView):
    """Shared searchable, paginated list for the six content modules."""

    template_name = 'dashboard/content_list.html'
    context_object_name = 'records'
    paginate_by = 20
    module_label = ''
    module_url_name = ''  # e.g. 'education'
    search_fields = ()
    columns = ()

    def get_queryset(self):
        queryset = self.model.objects.all()
        if self.model._meta.ordering:
            queryset = queryset.order_by(*self.model._meta.ordering)
        query = (self.request.GET.get('q') or '').strip()
        if query and self.search_fields:
            condition = Q()
            for field in self.search_fields:
                condition |= Q(**{f'{field}__icontains': query})
            queryset = queryset.filter(condition)
        return queryset

    def row_cells(self, obj):  # overriden per module
        return [str(obj)]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['module_label'] = self.module_label
        context['module_plural'] = getattr(self, 'module_plural', f'{self.module_label}s')
        context['columns'] = self.columns
        context['search_query'] = (self.request.GET.get('q') or '').strip()
        context['create_url'] = reverse(f'dashboard:{self.module_url_name}-create')
        rows = []
        for obj in context['object_list']:
            rows.append(
                {
                    'pk': obj.pk,
                    'cells': self.row_cells(obj),
                    'edit_url': reverse(f'dashboard:{self.module_url_name}-update', args=[obj.pk]),
                    'delete_url': reverse(f'dashboard:{self.module_url_name}-delete', args=[obj.pk]),
                }
            )
        context['table_rows'] = rows
        return context


class ContentCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    template_name = 'dashboard/content_form.html'
    module_label = ''
    module_url_name = ''

    def form_valid(self, form):
        response = super().form_valid(form)
        _log_object_activity(self.request, 'create', self.object)
        return response

    def get_success_url(self):
        return reverse_lazy(f'dashboard:{self.module_url_name}-list')

    def get_success_message(self, cleaned_data):
        return f'{self.module_label} created.'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_title'] = f'Add {self.module_label.lower()}'
        context['module_label'] = self.module_label
        context['module_plural'] = getattr(self, 'module_plural', f'{self.module_label}s')
        context['cancel_url'] = reverse_lazy(f'dashboard:{self.module_url_name}-list')
        return context


class ContentUpdateView(FileCleanupMixin, StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    template_name = 'dashboard/content_form.html'
    module_label = ''
    module_url_name = ''

    def form_valid(self, form):
        response = super().form_valid(form)
        _log_object_activity(self.request, 'update', self.object)
        return response

    def get_success_url(self):
        return reverse_lazy(f'dashboard:{self.module_url_name}-list')

    def get_success_message(self, cleaned_data):
        return f'{self.module_label} updated.'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_title'] = f'Edit {self.module_label.lower()}'
        context['module_label'] = self.module_label
        context['module_plural'] = getattr(self, 'module_plural', f'{self.module_label}s')
        context['cancel_url'] = reverse_lazy(f'dashboard:{self.module_url_name}-list')
        return context


class ContentDeleteView(StaffRequiredMixin, DeleteView):
    """Confirmation page (GET) + POST delete with safe file cleanup."""

    template_name = 'dashboard/content_confirm_delete.html'
    module_label = ''
    module_url_name = ''
    file_field_name = None

    def get_success_url(self):
        return reverse_lazy(f'dashboard:{self.module_url_name}-list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['module_label'] = self.module_label
        file_name = ''
        if self.file_field_name:
            upload = getattr(self.object, self.file_field_name, None)
            file_name = upload.name if upload else ''
        context['object_file_name'] = file_name
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        file_name = ''
        if self.file_field_name:
            upload = getattr(self.object, self.file_field_name, None)
            file_name = upload.name if upload else ''
        model_name = type(self.object).__name__
        object_pk = self.object.pk
        label = str(self.object)
        self.object.delete()
        _log_activity(self.request, 'delete', model_name, object_pk, label)
        if file_name:
            cleanup_unreferenced_file(
                file_name, exclude_model_name=model_name, exclude_field=self.file_field_name
            )
        django_messages.success(request, f'{self.module_label} â€œ{label}â€ deleted.')
        return HttpResponseRedirect(self.get_success_url())


# --- Education --------------------------------------------------------------

class EducationListView(ContentListView):
    model = Education
    module_label = 'Education'
    module_plural = 'Education'
    module_url_name = 'education'
    search_fields = ('degree', 'institution', 'description')
    columns = ('Qualification', 'Institution', 'Dates')

    def row_cells(self, obj):
        end = obj.end_date.strftime('%Y') if obj.end_date else 'Present'
        return [obj.degree, obj.institution, f'{obj.start_date:%Y} â€“ {end}']


class EducationCreateView(ContentCreateView):
    model = Education
    form_class = EducationForm
    module_label = 'Education'
    module_url_name = 'education'


class EducationUpdateView(ContentUpdateView):
    model = Education
    form_class = EducationForm
    module_label = 'Education'
    module_url_name = 'education'


class EducationDeleteView(ContentDeleteView):
    model = Education
    module_label = 'Education'
    module_url_name = 'education'


# --- Skills -----------------------------------------------------------------

class SkillListView(ContentListView):
    model = Skill
    module_label = 'Skill'
    module_url_name = 'skills'
    search_fields = ('name', 'description')
    columns = ('Skill', 'Category', 'Level')

    def row_cells(self, obj):
        return [obj.name, obj.get_category_display(), f'{obj.level}%' if obj.level else 'â€”']


class SkillCreateView(ContentCreateView):
    model = Skill
    form_class = SkillForm
    module_label = 'Skill'
    module_url_name = 'skills'


class SkillUpdateView(ContentUpdateView):
    model = Skill
    form_class = SkillForm
    module_label = 'Skill'
    module_url_name = 'skills'


class SkillDeleteView(ContentDeleteView):
    model = Skill
    module_label = 'Skill'
    module_url_name = 'skills'


# --- Projects ---------------------------------------------------------------

class ProjectListView(ContentListView):
    model = Project
    module_label = 'Project'
    module_url_name = 'projects'
    search_fields = ('title', 'description', 'technologies')
    columns = ('Title', 'Category', 'Status', 'Date', 'Image')

    def row_cells(self, obj):
        status = obj.get_status_display()
        if obj.is_featured:
            status += ' - Featured'
        if not obj.is_published:
            status += ' - Draft'
        return [
            obj.title,
            obj.get_category_display(),
            status,
            obj.date.strftime('%d %b %Y'),
            _file_label(obj.image),
        ]


class ProjectCreateView(ContentCreateView):
    model = Project
    form_class = ProjectForm
    module_label = 'Project'
    module_url_name = 'projects'


class ProjectUpdateView(ContentUpdateView):
    model = Project
    form_class = ProjectForm
    module_label = 'Project'
    module_url_name = 'projects'
    file_field_name = 'image'


class ProjectDeleteView(ContentDeleteView):
    model = Project
    module_label = 'Project'
    module_url_name = 'projects'
    file_field_name = 'image'


# --- Certifications ---------------------------------------------------------

class CertificationListView(ContentListView):
    model = Certification
    module_label = 'Certification'
    module_url_name = 'certifications'
    search_fields = ('name', 'issuer', 'description')
    columns = ('Certificate', 'Issuer', 'Date', 'File')

    def row_cells(self, obj):
        return [
            obj.name,
            obj.issuer or 'â€”',
            obj.date.strftime('%d %b %Y') if obj.date else 'â€”',
            _file_label(obj.certificate_file),
        ]


class CertificationCreateView(ContentCreateView):
    model = Certification
    form_class = CertificationForm
    module_label = 'Certification'
    module_url_name = 'certifications'


class CertificationUpdateView(ContentUpdateView):
    model = Certification
    form_class = CertificationForm
    module_label = 'Certification'
    module_url_name = 'certifications'
    file_field_name = 'certificate_file'


class CertificationDeleteView(ContentDeleteView):
    model = Certification
    module_label = 'Certification'
    module_url_name = 'certifications'
    file_field_name = 'certificate_file'


# --- Internships ------------------------------------------------------------

class InternshipListView(ContentListView):
    model = Internship
    module_label = 'Internship'
    module_url_name = 'internships'
    search_fields = ('role', 'organization', 'description')
    columns = ('Role', 'Organization', 'Dates', 'File')

    def row_cells(self, obj):
        end = obj.end_date.strftime('%b %Y') if obj.end_date else 'Present'
        return [
            obj.role,
            obj.organization,
            f'{obj.start_date:%b %Y} â€“ {end}',
            _file_label(obj.certificate_file),
        ]


class InternshipCreateView(ContentCreateView):
    model = Internship
    form_class = InternshipForm
    module_label = 'Internship'
    module_url_name = 'internships'


class InternshipUpdateView(ContentUpdateView):
    model = Internship
    form_class = InternshipForm
    module_label = 'Internship'
    module_url_name = 'internships'
    file_field_name = 'certificate_file'


class InternshipDeleteView(ContentDeleteView):
    model = Internship
    module_label = 'Internship'
    module_url_name = 'internships'
    file_field_name = 'certificate_file'


# --- Achievements -----------------------------------------------------------

class AchievementListView(ContentListView):
    model = Achievement
    module_label = 'Achievement'
    module_url_name = 'achievements'
    search_fields = ('title', 'description')
    columns = ('Achievement', 'Date', 'File')

    def row_cells(self, obj):
        return [
            obj.title,
            obj.date.strftime('%d %b %Y') if obj.date else 'â€”',
            _file_label(obj.certificate_file),
        ]


class AchievementCreateView(ContentCreateView):
    model = Achievement
    form_class = AchievementForm
    module_label = 'Achievement'
    module_url_name = 'achievements'


class AchievementUpdateView(ContentUpdateView):
    model = Achievement
    form_class = AchievementForm
    module_label = 'Achievement'
    module_url_name = 'achievements'
    file_field_name = 'certificate_file'


class AchievementDeleteView(ContentDeleteView):
    model = Achievement
    module_label = 'Achievement'
    module_url_name = 'achievements'
    file_field_name = 'certificate_file'


# --- Phase 3: Profile & Website Settings (SiteProfile singleton) ------------

from .dashboard_forms import ProfileForm, SettingsForm  # noqa: E402


class SingletonEditView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    """Edit the single SiteProfile row with safe multi-file cleanup."""

    file_fields = ()

    def get_object(self, queryset=None):
        obj = SiteProfile.load()
        self._old_files = {}
        for field_name in self.file_fields:
            upload = getattr(obj, field_name, None)
            self._old_files[field_name] = upload.name if upload else ''
        return obj

    def form_valid(self, form):
        response = super().form_valid(form)
        for field_name, old_name in getattr(self, '_old_files', {}).items():
            upload = getattr(self.object, field_name, None)
            new_name = upload.name if upload else ''
            if old_name and old_name != new_name:
                cleanup_unreferenced_file(
                    old_name,
                    exclude_model_name='SiteProfile',
                    exclude_pk=self.object.pk,
                    exclude_field=field_name,
                )
        _log_activity(
            self.request, 'update', 'SiteProfile', self.object.pk,
            getattr(self, 'log_label', 'SiteProfile'),
        )
        return response


class ProfileEditView(SingletonEditView):
    model = SiteProfile
    form_class = ProfileForm
    template_name = 'dashboard/profile_form.html'
    file_fields = ('photo', 'resume')
    log_label = 'Profile'

    def get_success_url(self):
        return reverse_lazy('dashboard:profile')

    def get_success_message(self, cleaned_data):
        return 'Profile updated. The public website now shows the new information.'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_title'] = 'Edit profile'
        return context


class SettingsEditView(SingletonEditView):
    model = SiteProfile
    form_class = SettingsForm
    template_name = 'dashboard/settings_form.html'
    file_fields = ('og_image', 'favicon')
    log_label = 'Website settings'

    def get_success_url(self):
        return reverse_lazy('dashboard:settings')

    def get_success_message(self, cleaned_data):
        return 'Website settings updated.'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_title'] = 'Website settings'
        return context


