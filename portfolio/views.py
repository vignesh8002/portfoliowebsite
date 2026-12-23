from django.shortcuts import get_object_or_404, render

from .models import (
    Achievement,
    Certification,
    Education,
    Internship,
    Project,
    SiteProfile,
    Skill,
)


def _skill_groups():
    """Group skills under their category, in the order categories are declared."""
    skills = list(Skill.objects.all())
    groups = []
    for value, label in Skill.Category.choices:
        items = [skill for skill in skills if skill.category == value]
        if items:
            groups.append({'value': value, 'label': label, 'skills': items})
    return groups


def _build_nav(
    *,
    profile,
    education,
    skill_groups,
    projects,
    internships,
    certifications,
    achievements,
):
    """Link only sections that have content so navigation never points at hidden sections."""
    sections = [
        ('about', 'About', bool(profile.about)),
        ('education', 'Education', bool(education)),
        ('skills', 'Skills', bool(skill_groups)),
        ('projects', 'Projects', bool(projects)),
        ('internships', 'Internships', bool(internships)),
        ('certifications', 'Certifications', bool(certifications)),
        ('achievements', 'Achievements', bool(achievements)),
    ]
    items = [
        {'id': section_id, 'label': label}
        for section_id, label, visible in sections
        if visible
    ]
    items.append({'id': 'contact', 'label': 'Contact'})
    return items


def _plain(text, limit=160):
    """Collapse whitespace and trim text for use in meta descriptions."""
    return ' '.join(text.split())[:limit]


def home(request):
    profile = SiteProfile.load()
    education = list(Education.objects.all())
    skill_groups = _skill_groups()
    projects = list(
        Project.objects.filter(is_published=True).order_by(
            '-is_featured', 'order', '-date', 'title'
        )
    )
    internships = list(Internship.objects.all())
    certifications = list(Certification.objects.all())
    achievements = list(Achievement.objects.all())
    nav_items = _build_nav(
        profile=profile,
        education=education,
        skill_groups=skill_groups,
        projects=projects,
        internships=internships,
        certifications=certifications,
        achievements=achievements,
    )
    meta_description = _plain(
        profile.headline or profile.intro or profile.about or 'Personal portfolio.'
    )
    context = {
        'profile': profile,
        'education': education,
        'skill_groups': skill_groups,
        'projects': projects,
        'internships': internships,
        'certifications': certifications,
        'achievements': achievements,
        'nav_items': nav_items,
        'section_numbers': {
            item['id']: f'{number:02d}'
            for number, item in enumerate(nav_items, start=1)
        },
        'meta_description': meta_description,
    }
    return render(request, 'portfolio/home.html', context)


def project_detail(request, slug):
    profile = SiteProfile.load()
    project = get_object_or_404(Project, slug=slug, is_published=True)
    context = {
        'profile': profile,
        'project': project,
        'nav_items': [],
        'meta_description': _plain(project.description),
    }
    return render(request, 'portfolio/project_detail.html', context)
