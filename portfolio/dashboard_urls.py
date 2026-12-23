"""Dashboard URLs: staff-only management area at /dashboard/."""

from django.urls import path

from . import dashboard_views

app_name = 'dashboard'


def _crud(prefix, name, list_view, create_view, update_view, delete_view):
    return [
        path(f'{prefix}/', list_view.as_view(), name=f'{name}-list'),
        path(f'{prefix}/new/', create_view.as_view(), name=f'{name}-create'),
        path(f'{prefix}/<int:pk>/edit/', update_view.as_view(), name=f'{name}-update'),
        path(f'{prefix}/<int:pk>/delete/', delete_view.as_view(), name=f'{name}-delete'),
    ]


urlpatterns = [
    path('', dashboard_views.OverviewView.as_view(), name='overview'),
    path('login/', dashboard_views.DashboardLoginView.as_view(), name='login'),
    path('logout/', dashboard_views.DashboardLogoutView.as_view(), name='logout'),
    path('messages/', dashboard_views.MessageListView.as_view(), name='message-list'),
    path('messages/<int:pk>/', dashboard_views.MessageDetailView.as_view(), name='message-detail'),
    path('messages/<int:pk>/mark-read/', dashboard_views.MessageMarkReadView.as_view(), name='message-mark-read'),
    path('messages/<int:pk>/delete/', dashboard_views.MessageDeleteView.as_view(), name='message-delete'),
    path('profile/', dashboard_views.ProfileEditView.as_view(), name='profile'),
    path('settings/', dashboard_views.SettingsEditView.as_view(), name='settings'),
]

urlpatterns += _crud(
    'education', 'education',
    dashboard_views.EducationListView, dashboard_views.EducationCreateView,
    dashboard_views.EducationUpdateView, dashboard_views.EducationDeleteView,
)
urlpatterns += _crud(
    'skills', 'skills',
    dashboard_views.SkillListView, dashboard_views.SkillCreateView,
    dashboard_views.SkillUpdateView, dashboard_views.SkillDeleteView,
)
urlpatterns += _crud(
    'projects', 'projects',
    dashboard_views.ProjectListView, dashboard_views.ProjectCreateView,
    dashboard_views.ProjectUpdateView, dashboard_views.ProjectDeleteView,
)
urlpatterns += _crud(
    'certifications', 'certifications',
    dashboard_views.CertificationListView, dashboard_views.CertificationCreateView,
    dashboard_views.CertificationUpdateView, dashboard_views.CertificationDeleteView,
)
urlpatterns += _crud(
    'internships', 'internships',
    dashboard_views.InternshipListView, dashboard_views.InternshipCreateView,
    dashboard_views.InternshipUpdateView, dashboard_views.InternshipDeleteView,
)
urlpatterns += _crud(
    'achievements', 'achievements',
    dashboard_views.AchievementListView, dashboard_views.AchievementCreateView,
    dashboard_views.AchievementUpdateView, dashboard_views.AchievementDeleteView,
)
