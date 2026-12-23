import hashlib
import logging
import re
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import ContactForm, _client_ip
from .models import (
    Achievement,
    Certification,
    ContactMessage,
    Education,
    Internship,
    Project,
    SiteProfile,
    Skill,
)

CONTACT_MAX_PER_HOUR = 5
CONTACT_WINDOW_SECONDS = 3600
CONTACT_DUPLICATE_WINDOW_SECONDS = 600

logger = logging.getLogger('portfolio.security')


def _contact_rate_key(request):
    digest = hashlib.sha256(_client_ip(request).encode()).hexdigest()[:32]
    return f'contact-submit:{digest}'


def _contact_rate_limited(request):
    return cache.get(_contact_rate_key(request), 0) >= CONTACT_MAX_PER_HOUR


def _record_contact_submission(request):
    key = _contact_rate_key(request)
    if cache.get(key, 0) == 0:
        cache.set(key, 1, timeout=CONTACT_WINDOW_SECONDS)
    else:
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=CONTACT_WINDOW_SECONDS)


def _is_duplicate_contact(cleaned):
    cutoff = timezone.now() - timedelta(seconds=CONTACT_DUPLICATE_WINDOW_SECONDS)
    return ContactMessage.objects.filter(
        email=cleaned['email'],
        message=cleaned['message'],
        created_at__gte=cutoff,
    ).exists()


def _skill_groups():
    """Group skills under their category, in the order categories are declared."""
    skills = list(Skill.objects.all())
    groups = []
    for value, label in Skill.Category.choices:
        items = [skill for skill in skills if skill.category == value]
        if items:
            groups.append({'value': value, 'label': label, 'skills': items})
    return groups


def _showcase_skill_groups(skill_groups):
    """Collapse categories into the reference card's two buckets.

    Programming & Web holds programming/software/ai_ml/design skills;
    Core ECE holds electronics and embedded skills.
    """
    buckets = {'Programming & Web': [], 'Core ECE': []}
    core_values = {Skill.Category.ELECTRONICS, Skill.Category.EMBEDDED}
    for group in skill_groups:
        key = 'Core ECE' if group['value'] in core_values else 'Programming & Web'
        buckets[key].extend(group['skills'])
    return [
        {'label': label, 'skills': skills}
        for label, skills in buckets.items()
        if skills
    ]


def _cgpa_chips(description):
    """Extract (label, value) semester CGPA pairs from an education description, e.g.
    "Semester 1 CGPA: 7.87 / 10" -> ("Semester 1", "7.87")."""
    chips = []
    for label, value in re.findall(
        r'(Semester\s+\d+)\s*CGPA\s*:\s*([0-9]+(?:\.[0-9]+)?)', description or '', re.I
    ):
        chips.append((label.strip(), value))
    return chips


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
    icons = {
        'about': 'users',
        'education': 'grad-cap',
        'skills': 'gear',
        'projects': 'code',
        'internships': 'folder',
        'certifications': 'award',
        'achievements': 'trophy',
    }
    sections = [
        ('about', 'About', bool(profile.about)),
        ('education', 'Education', bool(education)),
        ('skills', 'Skills', bool(skill_groups)),
        ('projects', 'Projects', bool(projects)),
        ('internships', 'Internships', bool(internships)),
        ('certifications', 'Certifications', bool(certifications)),
        ('achievements', 'Achievements', bool(achievements)),
    ]
    items = [{'id': 'top', 'label': 'Home', 'icon': 'home'}]
    items += [
        {'id': section_id, 'label': label, 'icon': icons.get(section_id, 'arrow-right')}
        for section_id, label, visible in sections
        if visible
    ]
    items.append({'id': 'contact', 'label': 'Contact', 'icon': 'mail'})
    return items


def _plain(text, limit=160):
    """Collapse whitespace and trim text for use in meta descriptions."""
    return ' '.join(text.split())[:limit]


def _canonical_url(path):
    """Canonical URL from the configured site URL only.

    Empty when DJANGO_SITE_URL is unset (local development), so no canonical
    is emitted rather than one derived from untrusted Host headers.
    """
    site_url = getattr(settings, 'SITE_URL', '').rstrip('/')
    return f'{site_url}{path}' if site_url else ''


def _absolute_url(request, path):
    """Absolute URL for sitemap entries: configured site URL wins."""
    site_url = getattr(settings, 'SITE_URL', '').rstrip('/')
    return f'{site_url}{path}' if site_url else request.build_absolute_uri(path)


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

    # Contact form (Django-backed; saved messages appear in the admin inbox).
    # Abuse guards: honeypot (silently dropped), per-IP hourly rate limit,
    # and identical-message duplicate suppression inside a short window.
    contact_sent = False
    if request.method == 'POST':
        contact_form = ContactForm(request.POST)
        if contact_form.is_valid():
            if contact_form.cleaned_data.get('company'):
                logger.warning('contact_honeypot_drop ip=%s', _client_ip(request))
                return redirect(f"{reverse('portfolio:home')}?sent=1#contact")
            if _contact_rate_limited(request):
                logger.warning('contact_rate_limited ip=%s', _client_ip(request))
                contact_form.add_error(
                    None,
                    'Too many messages from this network. Please wait a while and try again.',
                )
            elif _is_duplicate_contact(contact_form.cleaned_data):
                logger.info('contact_duplicate_suppressed ip=%s', _client_ip(request))
                return redirect(f"{reverse('portfolio:home')}?sent=1#contact")
            else:
                contact_form.save()
                _record_contact_submission(request)
                return redirect(f"{reverse('portfolio:home')}?sent=1#contact")
    else:
        contact_form = ContactForm()
        contact_sent = request.GET.get('sent') == '1'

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
        profile.seo_description
        or profile.headline or profile.intro or profile.about or 'Personal portfolio.'
    )
    og_image_url = (
        request.build_absolute_uri(profile.og_image.url) if profile.og_image else ''
    )
    context = {
        'profile': profile,
        'education': education,
        'skill_groups': skill_groups,
        'showcase_skill_groups': _showcase_skill_groups(skill_groups),
        'education_cgpas': _cgpa_chips(education[0].description) if education else [],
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
        'og_image_url': og_image_url,
        'canonical_url': _canonical_url('/'),
        'og_description': profile.og_description or meta_description,
        'contact_form': contact_form,
        'contact_sent': contact_sent,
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
        'og_image_url': (
            request.build_absolute_uri(profile.og_image.url) if profile.og_image else ''
        ),
        'canonical_url': _canonical_url(project.get_absolute_url()),
        'og_description': _plain(project.description),
    }
    return render(request, 'portfolio/project_detail.html', context)


def robots_txt(request):
    """Plain-text robots.txt: public pages allowed, private areas disallowed."""
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /dashboard/',
        'Disallow: /admin/',
    ]
    site_url = getattr(settings, 'SITE_URL', '').rstrip('/')
    if site_url:
        lines.append('')
        lines.append(f'Sitemap: {site_url}/sitemap.xml')
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain')


def sitemap_xml(request):
    """XML sitemap: home page plus published project pages only."""
    from xml.sax.saxutils import escape

    urls = [(_absolute_url(request, '/'), None, 'weekly', '1.0')]
    projects = Project.objects.filter(is_published=True).order_by('-updated_at', 'title')
    for project in projects:
        lastmod = project.updated_at.date().isoformat() if project.updated_at else None
        urls.append((_absolute_url(request, project.get_absolute_url()), lastmod, 'monthly', '0.8'))

    entries = []
    for loc, lastmod, changefreq, priority in urls:
        entry = f'<url><loc>{escape(loc)}</loc>'
        if lastmod:
            entry += f'<lastmod>{lastmod}</lastmod>'
        entry += f'<changefreq>{changefreq}</changefreq><priority>{priority}</priority></url>'
        entries.append(entry)

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(entries)
        + '\n</urlset>\n'
    )
    return HttpResponse(xml, content_type='application/xml')


def _error_context():
    try:
        profile = SiteProfile.load()
        return {
            'profile': profile,
            'og_description': profile.og_description or 'Personal portfolio.',
        }
    except Exception:  # noqa: BLE001 - error pages must render even if the DB is down
        return {'og_description': 'Personal portfolio.'}


def page_not_found(request, exception=None):
    return render(request, '404.html', _error_context(), status=404)


def server_error(request):
    return render(request, '500.html', _error_context(), status=500)
