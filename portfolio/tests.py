import os
from datetime import date
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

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
from .templatetags.portfolio_tags import initials


def make_image_upload(name='diagram.png', size=(32, 32)):
    """Return a valid in-memory PNG upload for ImageField tests."""
    buffer = BytesIO()
    Image.new('RGB', size, 'navy').save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def make_certificate_upload(name='certificate.pdf'):
    """Return a minimal in-memory PDF upload for certificate file tests."""
    return SimpleUploadedFile(name, b'%PDF-1.4 fake certificate', content_type='application/pdf')


def _use_temp_media(testcase):
    """Point MEDIA_ROOT at a throwaway directory for the rest of a test.

    Prevents dashboard/upload tests from writing junk files into the live
    media/ directory (which previously accumulated orphan test uploads).
    """
    tmp = TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    override = override_settings(MEDIA_ROOT=tmp.name)
    override.enable()
    testcase.addCleanup(override.disable)
    return tmp.name


class SiteProfileTests(TestCase):
    def test_save_always_targets_single_row_at_pk_1(self):
        first = SiteProfile.load()
        first.name = 'First'
        first.save()

        second = SiteProfile(name='Second')
        second.save()

        self.assertEqual(SiteProfile.objects.count(), 1)
        self.assertEqual(SiteProfile.load().pk, 1)
        self.assertEqual(SiteProfile.load().name, 'Second')


class ProjectModelTests(TestCase):
    def test_slug_is_generated_from_title(self):
        project = Project.objects.create(
            title='Line Follower Robot',
            description='A small autonomous robot.',
            date=date(2025, 1, 10),
        )
        self.assertEqual(project.slug, 'line-follower-robot')
        self.assertEqual(
            project.get_absolute_url(),
            reverse('portfolio:project_detail', args=['line-follower-robot']),
        )

    def test_slug_collisions_get_numeric_suffix(self):
        first = Project.objects.create(
            title='Sensor Node', description='First.', date=date(2025, 1, 1)
        )
        second = Project.objects.create(
            title='Sensor Node', description='Second.', date=date(2025, 2, 1)
        )
        self.assertEqual(first.slug, 'sensor-node')
        self.assertEqual(second.slug, 'sensor-node-2')

    def test_tech_list_splits_trims_and_skips_blanks(self):
        project = Project(
            title='T',
            description='D',
            date=date(2025, 1, 1),
            technologies=' C , STM32,, KiCad , ',
        )
        self.assertEqual(project.tech_list, ['C', 'STM32', 'KiCad'])

    def test_empty_technologies_gives_empty_list(self):
        project = Project(title='T', description='D', date=date(2025, 1, 1))
        self.assertEqual(project.tech_list, [])


class ValidationTests(TestCase):
    def test_skill_level_must_be_between_1_and_100(self):
        with self.assertRaises(ValidationError):
            Skill(name='Too high', level=101).full_clean()
        with self.assertRaises(ValidationError):
            Skill(name='Too low', level=0).full_clean()
        Skill(name='Valid', level=75).full_clean()

    def test_skill_level_is_optional(self):
        Skill(name='No level').full_clean()

    def test_project_image_size_is_limited(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            project = Project(
                title='Huge',
                description='D',
                date=date(2025, 1, 1),
                image=make_image_upload(),
            )
            # Pretend the configured limit is smaller than the uploaded PNG.
            with mock.patch('portfolio.models.MAX_IMAGE_SIZE_MB', 0.000001):
                with self.assertRaises(ValidationError) as caught:
                    project.full_clean()
            self.assertIn('image', caught.exception.message_dict)

    def test_valid_project_image_passes_validation(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            project = Project(
                title='Valid',
                description='D',
                date=date(2025, 1, 1),
                image=make_image_upload(),
            )
            project.full_clean()


class HomeViewTests(TestCase):
    def test_empty_portfolio_renders_setup_state(self):
        response = self.client.get(reverse('portfolio:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your portfolio is ready to fill in')
        self.assertNotContains(response, 'id="projects"')
        self.assertNotContains(response, 'id="about"')

    def test_published_content_is_rendered(self):
        profile = SiteProfile.load()
        profile.name = 'Test Owner'
        profile.headline = 'ECE student'
        profile.intro = 'Short intro.'
        profile.about = 'Longer background.'
        profile.email = 'owner@example.com'
        profile.save()
        Project.objects.create(
            title='Alpha Project',
            description='Alpha description.',
            technologies='C, STM32',
            date=date(2025, 3, 1),
            status=Project.Status.IN_PROGRESS,
        )
        Skill.objects.create(name='Embedded C', level=70)
        Education.objects.create(
            degree='B.Tech ECE', institution='Example Institute', start_date=date(2023, 8, 1)
        )
        Internship.objects.create(
            role='Embedded Intern',
            organization='Example Labs',
            start_date=date(2025, 6, 1),
            description='Worked on firmware.',
        )
        Certification.objects.create(
            name='Example Certificate',
            issuer='Example Body',
            date=date(2025, 5, 1),
        )
        Achievement.objects.create(title='Example Award', date=date(2025, 4, 1))

        response = self.client.get(reverse('portfolio:home'))

        for text in (
            'Test Owner',
            'ECE student',
            'Short intro.',
            'Longer background.',
            'Alpha Project',
            'Alpha description.',
            'In progress',
            'Embedded C',
            'B.Tech ECE',
            'Example Institute',
            'Embedded Intern',
            'Example Labs',
            'Example Certificate',
            'Example Award',
            'owner@example.com',
            'Present',
        ):
            self.assertContains(response, text)

        # The About section includes an identity card built from real profile data.
        self.assertContains(response, 'class="about__card reveal"')
        self.assertContains(response, 'class="about__facts"')
        self.assertContains(response, '>TO</span>')
        self.assertContains(response, 'about__status-dot')
        # The reference showcase cards render from the same database content.
        self.assertContains(response, 'showcase-card--education')
        self.assertContains(response, 'showcase-card--projects')
        self.assertContains(response, 'Innovate Together')
        self.assertContains(response, 'data-theme-toggle')

        for section_id in (
            'about',
            'education',
            'skills',
            'projects',
            'internships',
            'certifications',
            'achievements',
            'contact',
        ):
            self.assertContains(response, f'id="{section_id}"')

    def test_sections_without_data_are_hidden(self):
        response = self.client.get(reverse('portfolio:home'))
        for section_id in (
            'about',
            'education',
            'skills',
            'projects',
            'internships',
            'certifications',
            'achievements',
        ):
            self.assertNotContains(response, f'id="{section_id}"')
        self.assertContains(response, 'id="contact"')
        self.assertContains(response, 'Contact details are not published yet')

    def test_unpublished_projects_are_hidden(self):
        Project.objects.create(
            title='Draft Project',
            description='Not ready.',
            date=date(2025, 1, 1),
            is_published=False,
        )
        response = self.client.get(reverse('portfolio:home'))
        self.assertNotContains(response, 'Draft Project')
        self.assertNotContains(response, 'id="projects"')

    def test_featured_projects_come_first_then_manual_order(self):
        Project.objects.create(title='Regular A', description='A', date=date(2025, 1, 1), order=0)
        Project.objects.create(
            title='Featured Z', description='Z', date=date(2024, 1, 1), order=9, is_featured=True
        )
        Project.objects.create(title='Regular B', description='B', date=date(2025, 2, 1), order=1)
        response = self.client.get(reverse('portfolio:home'))
        titles = [project.title for project in response.context['projects']]
        self.assertEqual(titles, ['Featured Z', 'Regular A', 'Regular B'])

    def test_nav_only_links_visible_sections(self):
        Project.objects.create(title='Only Project', description='D', date=date(2025, 1, 1))
        response = self.client.get(reverse('portfolio:home'))
        labels = [item['label'] for item in response.context['nav_items']]
        self.assertEqual(labels, ['Home', 'Projects', 'Contact'])

    def test_empty_nav_contains_only_contact(self):
        response = self.client.get(reverse('portfolio:home'))
        ids = [item['id'] for item in response.context['nav_items']]
        self.assertEqual(ids, ['top', 'contact'])

    def test_project_links_are_only_rendered_when_present(self):
        Project.objects.create(title='No Links', description='D', date=date(2025, 1, 1))
        response = self.client.get(reverse('portfolio:home'))
        self.assertContains(response, 'No Links')
        self.assertNotContains(response, 'target="_blank"')

        Project.objects.create(
            title='With Links',
            description='D2',
            date=date(2025, 1, 2),
            github_url='https://github.com/example/repo',
            live_demo_url='https://example.com/demo',
        )
        response = self.client.get(reverse('portfolio:home'))
        self.assertContains(response, 'https://github.com/example/repo')
        self.assertContains(response, 'https://example.com/demo')
        self.assertContains(response, 'rel="noopener noreferrer"')

    def test_contact_social_links_render_in_header_contact_and_footer(self):
        profile = SiteProfile.load()
        profile.name = 'Vignesh K'
        profile.email = 'vigneshkumar0813@gmail.com'
        profile.linkedin_url = 'https://www.linkedin.com/in/vignesh-k-ece'
        profile.github_url = 'https://github.com/vignesh8002'
        profile.save()

        response = self.client.get(reverse('portfolio:home'))

        self.assertContains(response, 'id="contact-title"')
        self.assertContains(response, "Let's Connect")
        self.assertContains(response, 'All rights reserved.')
        # Hero "Get in touch" + hero social icon, contact email chip, contact
        # email button, footer mail icon and the visible footer email link.
        self.assertContains(
            response, 'href="mailto:vigneshkumar0813@gmail.com"', count=6
        )
        self.assertContains(response, 'class="site-footer__email"', count=1)
        self.assertContains(
            response, '<span>vigneshkumar0813@gmail.com</span>', count=1
        )
        self.assertContains(response, 'class="btn btn--primary contact-card__cta"', count=1)
        self.assertContains(
            response, 'href="https://www.linkedin.com/in/vignesh-k-ece"', count=4
        )
        self.assertContains(
            response, 'href="https://github.com/vignesh8002"', count=4
        )
        # Header (2), hero socials (2), contact channel cards (2) and footer icons (2) open in a new tab.
        self.assertContains(response, 'rel="noopener noreferrer"', count=8)
        self.assertContains(response, 'class="header-socials__link"', count=2)
        self.assertContains(response, 'class="contact-channel ', count=2)
        self.assertContains(response, 'class="footer-social"', count=3)

    def test_contact_and_socials_are_hidden_when_not_configured(self):
        response = self.client.get(reverse('portfolio:home'))
        self.assertContains(response, "Let's Connect")
        self.assertContains(response, 'Contact details are not published yet')
        self.assertNotContains(response, 'header-socials')
        self.assertNotContains(response, 'footer-social')
        self.assertNotContains(response, 'site-footer__email')
        self.assertNotContains(response, 'contact-channel')
        self.assertNotContains(response, 'mailto:')
        self.assertNotContains(response, 'target="_blank"')

    def test_only_configured_contact_channels_render(self):
        profile = SiteProfile.load()
        profile.linkedin_url = 'https://www.linkedin.com/in/vignesh-k-ece'
        profile.save()

        response = self.client.get(reverse('portfolio:home'))
        # No name is set here, so the hero shows its empty state without socials:
        # header, contact channel and footer icon.
        self.assertContains(response, 'href="https://www.linkedin.com/in/vignesh-k-ece"', count=3)
        self.assertNotContains(response, 'github.com/vignesh8002')
        self.assertNotContains(response, 'contact-card--email')
        self.assertNotContains(response, 'mailto:')
        self.assertNotContains(response, 'Contact details are not published yet')


class InitialsFilterTests(TestCase):
    def test_initials_returns_up_to_two_uppercase_letters(self):
        self.assertEqual(initials('Vignesh K'), 'VK')
        self.assertEqual(initials('vignesh'), 'V')
        self.assertEqual(initials('  '), 'P')
        self.assertEqual(initials(None), 'P')


class ContactFormTests(TestCase):
    def test_contact_form_is_rendered_on_home(self):
        response = self.client.get(reverse('portfolio:home'))
        self.assertContains(response, 'Send a message')
        self.assertContains(response, 'class="contact-form"')
        self.assertContains(response, 'name="message"')

    def test_valid_contact_form_saves_message_and_redirects(self):
        response = self.client.post(
            reverse('portfolio:home'),
            {
                'name': 'Test Visitor',
                'email': 'visitor@example.com',
                'subject': 'Hello',
                'message': 'I would like to discuss an opportunity.',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith('/?sent=1'))
        message = ContactMessage.objects.get()
        self.assertEqual(message.email, 'visitor@example.com')
        self.assertEqual(message.subject, 'Hello')
        self.assertFalse(message.is_read)

    def test_invalid_contact_form_does_not_save(self):
        response = self.client.post(
            reverse('portfolio:home'),
            {'name': '', 'email': 'not-an-email', 'subject': '', 'message': ''},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertTrue(response.context['contact_form'].errors)

    def test_cgpa_chips_render_in_showcase_from_description(self):
        Education.objects.create(
            degree='B.E. ECE',
            institution='Example Institute',
            start_date=date(2025, 8, 1),
            description='Semester 1 CGPA: 7.87 / 10 (2025–26)\nSemester 2 CGPA: 8.26 / 10',
        )
        response = self.client.get(reverse('portfolio:home'))
        self.assertEqual(
            response.context['education_cgpas'],
            [('Semester 1', '7.87'), ('Semester 2', '8.26')],
        )
        self.assertContains(response, 'showcase-cgpa__value">7.87')
        self.assertContains(response, 'showcase-cgpa__value">8.26')


class CertificateViewerTests(TestCase):
    def test_certificate_file_renders_viewer_link_everywhere(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            cert = Certification.objects.create(
                name='Digital Circuits', issuer='NPTEL', date=date(2026, 10, 31)
            )
            cert.certificate_file.save(
                'nptel.pdf', make_certificate_upload('nptel.pdf'), save=True
            )
            internship = Internship.objects.create(
                role='Python Intern', organization='CodeAlpha', start_date=date(2026, 6, 10),
                description='Python internship.',
            )
            internship.certificate_file.save(
                'codealpha.pdf', make_certificate_upload('codealpha.pdf'), save=True
            )
            achievement = Achievement.objects.create(title='Hackathon Win', date=date(2026, 9, 8))
            achievement.certificate_file.save(
                'sih.pdf', make_certificate_upload('sih.pdf'), save=True
            )

            response = self.client.get(reverse('portfolio:home'))
            self.assertContains(response, 'View certificate')
            self.assertContains(response, 'data-certificate-viewer')
            self.assertContains(response, '/certificates/nptel.pdf')
            self.assertContains(response, '/certificates/codealpha.pdf')
            self.assertContains(response, '/certificates/sih.pdf')
            # The shared viewer dialog is present in the base layout.
            self.assertContains(response, 'data-certificate-viewer-modal')
            self.assertContains(response, 'data-certificate-download')

    def test_no_viewer_link_without_certificate_file(self):
        Certification.objects.create(name='No File Cert', issuer='Issuer')
        response = self.client.get(reverse('portfolio:home'))
        self.assertNotContains(response, 'View certificate')

    def test_oversized_certificate_fails_validation(self):
        cert = Certification(name='Big', issuer='Issuer')
        cert.certificate_file = make_certificate_upload('big.pdf')
        with mock.patch('portfolio.models.MAX_IMAGE_SIZE_MB', 0.000001):
            with self.assertRaises(ValidationError) as caught:
                cert.full_clean()
        self.assertIn('certificate_file', caught.exception.message_dict)


class ProjectDetailViewTests(TestCase):
    def test_published_project_detail_renders(self):
        project = Project.objects.create(
            title='Detail Project',
            description='First paragraph.\n\nSecond paragraph.',
            technologies='Python, Django',
            date=date(2025, 1, 1),
            github_url='https://github.com/example/detail',
        )
        response = self.client.get(project.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Detail Project')
        self.assertContains(response, 'First paragraph.')
        self.assertContains(response, 'Second paragraph.')
        self.assertContains(response, 'Django')
        self.assertContains(response, 'https://github.com/example/detail')

    def test_unpublished_project_detail_is_404(self):
        project = Project.objects.create(
            title='Secret', description='Hidden.', date=date(2025, 1, 1), is_published=False
        )
        response = self.client.get(project.get_absolute_url())
        self.assertEqual(response.status_code, 404)


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.staff = user_model.objects.create_user(
            username='dashboard-staff', password='test-password-123', is_staff=True
        )
        cls.plain = user_model.objects.create_user(
            username='dashboard-plain', password='test-password-123'
        )

    def test_anonymous_users_are_redirected_to_dashboard_login(self):
        for url_name in ('dashboard:overview', 'dashboard:message-list'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 302)
            self.assertIn('/dashboard/login/', response['Location'])

        login_response = self.client.get(reverse('dashboard:login'))
        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, 'Portfolio Dashboard')
        self.assertContains(login_response, 'Sign in')

    def test_non_staff_users_get_403(self):
        self.client.force_login(self.plain)
        for url_name in ('dashboard:overview', 'dashboard:message-list'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 403)

    def test_staff_overview_shows_real_stats_checklist_and_recent(self):
        Project.objects.create(title='Dash Project', description='D', date=date(2026, 1, 1))
        Certification.objects.create(name='Digital Circuits', issuer='NPTEL')
        Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING)

        self.client.force_login(self.staff)
        response = self.client.get(reverse('dashboard:overview'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Content completeness')
        self.assertContains(response, 'Certification: Digital Circuits')
        self.assertContains(response, 'Recently updated')
        self.assertContains(response, 'Dash Project')
        # Phase 3: Profile/Settings are live sidebar links now.
        self.assertContains(response, '/dashboard/profile/')
        self.assertContains(response, '/dashboard/settings/')
        self.assertContains(response, 'Preview Website')
        self.assertContains(response, 'Django Admin')

    def test_inbox_search_detail_marks_read_and_reply_link(self):
        first = ContactMessage.objects.create(
            name='Visitor One', email='one@example.com', subject='Hello', message='First body'
        )
        ContactMessage.objects.create(
            name='Visitor Two', email='two@example.com', subject='Other', message='Second body'
        )

        self.client.force_login(self.staff)
        response = self.client.get(reverse('dashboard:message-list'))
        self.assertContains(response, 'Visitor One')
        self.assertContains(response, 'Visitor Two')

        response = self.client.get(reverse('dashboard:message-list'), {'q': 'one@example'})
        self.assertContains(response, 'Visitor One')
        self.assertNotContains(response, 'Visitor Two')

        response = self.client.get(reverse('dashboard:message-detail', args=[first.pk]))
        self.assertContains(response, 'Reply via email')
        self.assertContains(response, 'mailto:one@example.com')
        first.refresh_from_db()
        self.assertTrue(first.is_read)

    def test_mark_read_toggle_and_delete_confirmation_flow(self):
        message = ContactMessage.objects.create(
            name='To Delete', email='del@example.com', subject='Bye', message='Body'
        )
        self.client.force_login(self.staff)

        response = self.client.post(reverse('dashboard:message-mark-read', args=[message.pk]))
        self.assertEqual(response.status_code, 302)
        message.refresh_from_db()
        self.assertTrue(message.is_read)

        # Accessible dialog markup ships with the list/detail pages…
        response = self.client.get(reverse('dashboard:message-list'))
        self.assertContains(response, 'data-confirm-dialog')
        # …and the no-JS confirmation page renders on GET.
        response = self.client.get(reverse('dashboard:message-delete', args=[message.pk]))
        self.assertContains(response, 'Delete this message?')

        response = self.client.post(reverse('dashboard:message-delete', args=[message.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ContactMessage.objects.filter(pk=message.pk).exists())

    def test_logout_redirects_to_login(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse('dashboard:logout'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/dashboard/login/', response['Location'])
        response = self.client.get(reverse('dashboard:overview'))
        self.assertEqual(response.status_code, 302)


class DashboardCrudTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.staff = user_model.objects.create_user(
            username='crud-staff', password='test-password-123', is_staff=True
        )
        cls.plain = user_model.objects.create_user(
            username='crud-plain', password='test-password-123'
        )

    def _module_configs(self):
        return [
            {
                'url_name': 'education',
                'model': Education,
                'edit_field': 'degree',
                'create': {
                    'degree': 'B.E. ECE', 'institution': 'Example Institute',
                    'start_date': '2025-08-01', 'end_date': '', 'description': '', 'order': 0,
                },
                'edited': 'degree', 'edited_value': 'B.E. ECE Updated',
            },
            {
                'url_name': 'skills',
                'model': Skill,
                'create': {
                    'name': 'Python', 'category': 'programming', 'description': '',
                    'level': '', 'order': 0,
                },
                'edited': 'name', 'edited_value': 'Python Updated',
            },
            {
                'url_name': 'projects',
                'model': Project,
                'create': {
                    'title': 'Dash Project', 'slug': '', 'description': 'Built in dashboard.',
                    'technologies': 'Python, Django', 'category': 'software',
                    'status': 'completed', 'date': '2026-01-15', 'github_url': '',
                    'live_demo_url': '', 'is_published': 'on', 'order': 0,
                },
                'edited': 'title', 'edited_value': 'Dash Project Updated',
            },
            {
                'url_name': 'certifications',
                'model': Certification,
                'create': {
                    'name': 'Digital Circuits', 'issuer': 'NPTEL', 'date': '2026-10-31',
                    'credential_url': '', 'description': '', 'order': 0,
                },
                'edited': 'name', 'edited_value': 'Digital Circuits Updated',
            },
            {
                'url_name': 'internships',
                'model': Internship,
                'create': {
                    'role': 'Python Intern', 'organization': 'CodeAlpha',
                    'start_date': '2026-06-10', 'end_date': '2026-07-10',
                    'description': 'Internship.', 'order': 0,
                },
                'edited': 'role', 'edited_value': 'Python Intern Updated',
            },
            {
                'url_name': 'achievements',
                'model': Achievement,
                'create': {
                    'title': 'Hackathon Win', 'date': '2026-09-08',
                    'description': 'Won.', 'order': 0,
                },
                'edited': 'title', 'edited_value': 'Hackathon Win Updated',
            },
        ]

    def test_all_six_modules_support_full_crud(self):
        self.client.force_login(self.staff)
        for config in self._module_configs():
            with self.subTest(module=config['url_name']):
                model, name = config['model'], config['url_name']
                # Create
                response = self.client.post(
                    reverse(f'dashboard:{name}-create'), config['create']
                )
                self.assertEqual(response.status_code, 302, response.context)
                self.assertTrue(model.objects.exists())
                record = model.objects.order_by('pk').last()
                # List + search
                response = self.client.get(reverse(f'dashboard:{name}-list'))
                self.assertContains(response, 'Add new')
                # Edit
                edit_data = dict(config['create'])
                edit_data[config['edited']] = config['edited_value']
                response = self.client.post(
                    reverse(f'dashboard:{name}-update', args=[record.pk]), edit_data
                )
                self.assertEqual(response.status_code, 302, response.context)
                record.refresh_from_db()
                self.assertEqual(getattr(record, config['edited']), config['edited_value'])
                # Delete (confirmation page then POST)
                response = self.client.get(reverse(f'dashboard:{name}-delete', args=[record.pk]))
                self.assertContains(response, 'Delete this')
                response = self.client.post(reverse(f'dashboard:{name}-delete', args=[record.pk]))
                self.assertEqual(response.status_code, 302)
                self.assertFalse(model.objects.filter(pk=record.pk).exists())

    def test_crud_access_control_for_all_modules(self):
        for config in self._module_configs():
            name = config['url_name']
            with self.subTest(module=name):
                self.client.logout()
                response = self.client.get(reverse(f'dashboard:{name}-list'))
                self.assertEqual(response.status_code, 302)
                self.assertIn('/dashboard/login/', response['Location'])

                self.client.force_login(self.plain)
                self.assertEqual(self.client.get(reverse(f'dashboard:{name}-list')).status_code, 403)
                self.assertEqual(self.client.get(reverse(f'dashboard:{name}-create')).status_code, 403)
                self.client.logout()

    def test_invalid_form_creates_no_record_and_shows_errors(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:education-create'),
            {'degree': 'B.E.', 'institution': '', 'start_date': '2025-08-01', 'order': 0},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'This field is required.')
        self.assertEqual(Education.objects.count(), 0)

    def test_bad_extension_and_oversized_certificate_uploads_rejected(self):
        self.client.force_login(self.staff)
        base = {
            'name': 'Cert', 'issuer': 'Issuer', 'date': '2026-01-01',
            'credential_url': '', 'description': '', 'order': 0,
        }
        # Disallowed extension
        response = self.client.post(
            reverse('dashboard:certifications-create'),
            {**base, 'certificate_file': SimpleUploadedFile('evil.exe', b'MZ', content_type='application/octet-stream')},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Certification.objects.count(), 0)

        # Oversized (limit patched tiny, like the project image test)
        with mock.patch('portfolio.models.MAX_IMAGE_SIZE_MB', 0.000001):
            response = self.client.post(
                reverse('dashboard:certifications-create'),
                {**base, 'certificate_file': make_certificate_upload('big.pdf')},
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Certificate must be')
        self.assertEqual(Certification.objects.count(), 0)

    def test_dashboard_changes_reflect_on_public_site(self):
        _use_temp_media(self)
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:projects-create'),
            {
                'title': 'Public Reflection Project', 'slug': '', 'description': 'Shown publicly.',
                'technologies': 'Django', 'category': 'software', 'status': 'completed',
                'date': '2026-02-01', 'github_url': '', 'live_demo_url': '',
                'is_published': 'on', 'order': 0,
            },
        )
        self.assertEqual(response.status_code, 302, response.context)
        home = self.client.get(reverse('portfolio:home'))
        self.assertContains(home, 'Public Reflection Project')

        # Unpublished projects created in the dashboard stay hidden publicly.
        self.client.post(
            reverse('dashboard:projects-create'),
            {
                'title': 'Hidden Draft Project', 'slug': '', 'description': 'Draft.',
                'technologies': '', 'category': 'software', 'status': 'planned',
                'date': '2026-02-02', 'github_url': '', 'live_demo_url': '', 'order': 0,
            },
        )
        home = self.client.get(reverse('portfolio:home'))
        self.assertNotContains(home, 'Hidden Draft Project')

        # Certificate uploaded via dashboard becomes viewable on the public site.
        self.client.post(
            reverse('dashboard:certifications-create'),
            {
                'name': 'Reflected Cert', 'issuer': 'Issuer', 'date': '2026-03-01',
                'credential_url': '', 'description': '',
                'certificate_file': make_certificate_upload('reflected.pdf'), 'order': 0,
            },
        )
        home = self.client.get(reverse('portfolio:home'))
        self.assertContains(home, 'View certificate')

        # Deleting an achievement removes it publicly.
        achievement = Achievement.objects.create(title='Publicly Gone Award', date=date(2026, 4, 1))
        self.assertContains(self.client.get(reverse('portfolio:home')), 'Publicly Gone Award')
        self.client.post(reverse('dashboard:achievements-delete', args=[achievement.pk]))
        self.assertNotContains(self.client.get(reverse('portfolio:home')), 'Publicly Gone Award')

    def test_project_image_upload_replace_and_delete_cleanup(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                reverse('dashboard:projects-create'),
                {
                    'title': 'Image Project', 'slug': '', 'description': 'Has image.',
                    'image': make_image_upload('first.png'), 'technologies': '',
                    'category': 'software', 'status': 'completed', 'date': '2026-01-01',
                    'github_url': '', 'live_demo_url': '', 'is_published': 'on', 'order': 0,
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            project = Project.objects.get(title='Image Project')
            first_path = os.path.join(media_root, project.image.name)
            self.assertTrue(os.path.exists(first_path))

            # Replace: old physical file removed after successful save.
            response = self.client.post(
                reverse('dashboard:projects-update', args=[project.pk]),
                {
                    'title': 'Image Project', 'slug': project.slug, 'description': 'Has image.',
                    'image': make_image_upload('second.png'), 'technologies': '',
                    'category': 'software', 'status': 'completed', 'date': '2026-01-01',
                    'github_url': '', 'live_demo_url': '', 'is_published': 'on', 'order': 0,
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            project.refresh_from_db()
            self.assertTrue(project.image.name.endswith('second.png'))
            self.assertFalse(os.path.exists(first_path))

    def test_certificate_replace_shared_file_safety_and_delete_cleanup(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            def cert_post_create(name, filename):
                response = self.client.post(
                    reverse('dashboard:certifications-create'),
                    {
                        'name': name, 'issuer': 'Issuer', 'date': '2026-01-01',
                        'credential_url': '', 'description': '',
                        'certificate_file': make_certificate_upload(filename), 'order': 0,
                    },
                )
                self.assertEqual(response.status_code, 302, response.context)
                return Certification.objects.get(name=name)

            first = cert_post_create('First Cert', 'first.pdf')
            first_path = os.path.join(media_root, first.certificate_file.name)
            self.assertTrue(os.path.exists(first_path))

            # Replace via dashboard update: old file deleted (unreferenced).
            response = self.client.post(
                reverse('dashboard:certifications-update', args=[first.pk]),
                {
                    'name': 'First Cert', 'issuer': 'Issuer', 'date': '2026-01-01',
                    'credential_url': '', 'description': '',
                    'certificate_file': make_certificate_upload('second.pdf'), 'order': 0,
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            first.refresh_from_db()
            self.assertFalse(os.path.exists(first_path))

            # Shared file: two records reference the same physical file.
            shared = cert_post_create('Shared Cert', 'shared.pdf')
            shared_path = os.path.join(media_root, shared.certificate_file.name)
            second = cert_post_create('Second Shared', 'other.pdf')
            second.certificate_file.name = shared.certificate_file.name
            second.save(update_fields=['certificate_file'])

            self.client.post(reverse('dashboard:certifications-delete', args=[shared.pk]))
            self.assertTrue(os.path.exists(shared_path), 'shared file must survive first delete')

            self.client.post(reverse('dashboard:certifications-delete', args=[second.pk]))
            self.assertFalse(os.path.exists(shared_path), 'unreferenced file should be cleaned up')

    def test_failed_validation_keeps_existing_file(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            cert = Certification.objects.create(name='Keep File Cert', issuer='Issuer')
            cert.certificate_file.save('keep.pdf', make_certificate_upload('keep.pdf'), save=True)
            keep_path = os.path.join(media_root, cert.certificate_file.name)
            self.assertTrue(os.path.exists(keep_path))

            with mock.patch('portfolio.models.MAX_IMAGE_SIZE_MB', 0.000001):
                response = self.client.post(
                    reverse('dashboard:certifications-update', args=[cert.pk]),
                    {
                        'name': 'Keep File Cert', 'issuer': 'Issuer', 'date': '',
                        'credential_url': '', 'description': '',
                        'certificate_file': make_certificate_upload('huge.pdf'), 'order': 0,
                    },
                )
            self.assertEqual(response.status_code, 200)
            cert.refresh_from_db()
            self.assertTrue(cert.certificate_file.name.endswith('keep.pdf'))
            self.assertTrue(os.path.exists(keep_path))

    def test_search_and_pagination_in_list(self):
        for index in range(25):
            Skill.objects.create(name=f'Skill {index:02d}', category=Skill.Category.PROGRAMMING)
        self.client.force_login(self.staff)
        response = self.client.get(reverse('dashboard:skills-list'))
        self.assertContains(response, 'Skill 00')
        self.assertContains(response, 'Page 1 of 2')
        response = self.client.get(reverse('dashboard:skills-list'), {'q': 'Skill 07'})
        self.assertContains(response, 'Skill 07')
        self.assertNotContains(response, 'Skill 08')


class DashboardProfileSettingsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.staff = user_model.objects.create_user(
            username='profile-staff', password='test-password-123', is_staff=True
        )
        cls.plain = user_model.objects.create_user(
            username='profile-plain', password='test-password-123'
        )

    def _profile_post(self, **overrides):
        data = {
            'name': 'Vignesh K', 'headline': 'ECE Student', 'intro': 'Intro text.',
            'about': 'About text.', 'location': '', 'tagline': 'Custom Tagline',
            'motto': 'Shine Bright', 'chip_label': 'ECE', 'hero_badge_1': 'Custom Badge One',
            'hero_badge_2': 'Custom Badge Two', 'hero_badge_3': 'Custom Badge Three',
            'highlights': 'First highlight\nSecond highlight',
            'cta_title': 'Custom CTA Title', 'cta_text': 'Custom CTA text.',
            'email': 'owner@example.com', 'phone': '', 'github_url': '',
            'linkedin_url': '', 'other_url': '', 'other_url_label': '',
        }
        data.update(overrides)
        return data

    def test_profile_and_settings_access_control(self):
        for url_name in ('dashboard:profile', 'dashboard:settings'):
            self.client.logout()
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 302)
            self.assertIn('/dashboard/login/', response['Location'])
            self.client.force_login(self.plain)
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 403)
            self.client.logout()

        self.client.force_login(self.staff)
        for url_name in ('dashboard:profile', 'dashboard:settings'):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Save')

    def test_profile_update_with_photo_reflects_publicly(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                reverse('dashboard:profile'),
                self._profile_post(photo=make_image_upload('me.png')),
            )
            self.assertEqual(response.status_code, 302, response.context)
            profile = SiteProfile.load()
            self.assertEqual(profile.tagline, 'Custom Tagline')
            self.assertTrue(profile.photo.name.endswith('me.png'))

            # Showcase (with the CTA card) only renders when related content exists.
            Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING)
            home = self.client.get(reverse('portfolio:home'))
            self.assertContains(home, 'Custom Tagline')
            self.assertContains(home, 'Custom Badge One')
            self.assertContains(home, 'Custom CTA Title')
            self.assertContains(home, 'First highlight')
            self.assertContains(home, 'Profile photograph of Vignesh K')
            self.assertContains(home, 'hero__portrait')

    def test_blank_hero_fields_fall_back_to_defaults_publicly(self):
        Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING)
        profile = SiteProfile.load()
        profile.name = 'Vignesh K'
        profile.save()
        home = self.client.get(reverse('portfolio:home'))
        self.assertContains(home, 'Innovating Today, Connecting Tomorrow')
        self.assertContains(home, 'Embedded Systems')
        self.assertContains(home, 'Innovate Together')

    def test_invalid_photo_content_rejected(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:profile'),
            self._profile_post(
                photo=SimpleUploadedFile('fake.png', b'not an image', content_type='image/png')
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Upload a valid image')
        self.assertFalse(SiteProfile.load().photo)

    def test_oversized_photo_rejected(self):
        self.client.force_login(self.staff)
        with mock.patch('portfolio.models.MAX_IMAGE_SIZE_MB', 0.000001):
            response = self.client.post(
                reverse('dashboard:profile'),
                self._profile_post(photo=make_image_upload('big.png')),
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Image must be')
        self.assertFalse(SiteProfile.load().photo)

    def test_resume_content_validation_and_valid_uploads(self):
        _use_temp_media(self)
        self.client.force_login(self.staff)
        # Text bytes masquerading as a PDF are rejected by content check.
        response = self.client.post(
            reverse('dashboard:profile'),
            self._profile_post(
                resume=SimpleUploadedFile('resume.pdf', b'plain text', content_type='application/pdf')
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'does not look like a valid PDF or DOCX')
        self.assertFalse(SiteProfile.load().resume)

        # Real PDF magic header passes.
        response = self.client.post(
            reverse('dashboard:profile'),
            self._profile_post(
                resume=SimpleUploadedFile('resume.pdf', b'%PDF-1.4 fake', content_type='application/pdf')
            ),
        )
        self.assertEqual(response.status_code, 302, response.context)
        self.assertTrue(SiteProfile.load().resume.name.endswith('.pdf'))

        # DOCX (ZIP) magic passes; bad extension is rejected by the field validator.
        response = self.client.post(
            reverse('dashboard:profile'),
            self._profile_post(
                resume=SimpleUploadedFile('resume.docx', b'PK\x03\x04rest', content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            ),
        )
        self.assertEqual(response.status_code, 302, response.context)
        response = self.client.post(
            reverse('dashboard:profile'),
            self._profile_post(
                resume=SimpleUploadedFile('resume.exe', b'%PDF-1.4', content_type='application/pdf')
            ),
        )
        self.assertEqual(response.status_code, 200)

    def test_photo_replace_shared_with_og_image_is_protected_then_cleaned(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            profile = SiteProfile.load()
            profile.name = 'Vignesh K'
            profile.photo.save('shared-profile.png', make_image_upload('shared-profile.png'), save=True)
            shared_path = os.path.join(media_root, profile.photo.name)
            # Same physical file referenced by the OG image field too.
            profile.og_image.name = profile.photo.name
            profile.save(update_fields=['og_image'])
            self.assertTrue(os.path.exists(shared_path))

            # Replacing the photo must NOT delete the still-referenced file.
            response = self.client.post(
                reverse('dashboard:profile'),
                self._profile_post(photo=make_image_upload('new-photo.png')),
            )
            self.assertEqual(response.status_code, 302, response.context)
            self.assertTrue(os.path.exists(shared_path))

            # Clearing the OG image (last reference) removes the physical file.
            response = self.client.post(
                reverse('dashboard:settings'),
                {
                    'seo_title': '', 'seo_description': '', 'og_title': '',
                    'og_description': '', 'og_image-clear': 'on',
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            self.assertFalse(os.path.exists(shared_path))

    def test_settings_seo_fields_reflect_on_public_site(self):
        self.client.force_login(self.staff)
        profile = SiteProfile.load()
        profile.name = 'Vignesh K'
        profile.headline = 'ECE Student'
        profile.save()
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                reverse('dashboard:settings'),
                {
                    'seo_title': 'Custom SEO Title',
                    'seo_description': 'Custom meta description.',
                    'og_title': 'Custom OG Title',
                    'og_description': 'Custom OG description.',
                    'og_image': make_image_upload('share.png'),
                    'favicon': make_image_upload('custom.png'),
                },
            )
            self.assertEqual(response.status_code, 302, response.context)

            home = self.client.get(reverse('portfolio:home'))
            self.assertContains(home, '<title>Custom SEO Title</title>')
            self.assertContains(home, 'content="Custom meta description."')
            self.assertContains(home, 'property="og:title" content="Custom OG Title"')
            self.assertContains(home, 'property="og:description" content="Custom OG description."')
            self.assertContains(home, '/media/seo/')
            self.assertContains(home, '/media/favicon/custom.png')

            # Project pages keep their own OG title/description.
            project = Project.objects.create(
                title='SEO Project', description='Project description.', date=date(2026, 5, 1)
            )
            detail = self.client.get(project.get_absolute_url())
            self.assertContains(detail, 'property="og:title" content="SEO Project')
            self.assertNotContains(detail, 'property="og:title" content="Custom OG Title"')


class SeoAndErrorPageTests(TestCase):
    def test_robots_txt_allows_public_and_disallows_private(self):
        response = self.client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Disallow: /dashboard/')
        self.assertContains(response, 'Disallow: /admin/')
        self.assertNotContains(response, 'Sitemap:')

        with override_settings(SITE_URL='https://example.com/'):
            # Trailing slash on the configured value is normalized away.
            response = self.client.get('/robots.txt')
            self.assertContains(response, 'Sitemap: https://example.com/sitemap.xml')

    def test_sitemap_lists_home_and_published_projects_only(self):
        Project.objects.create(
            title='Visible', description='D', date=date(2026, 1, 1), is_published=True
        )
        Project.objects.create(
            title='Draft Hidden', description='D', date=date(2026, 1, 2), is_published=False
        )
        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<loc>http://testserver/</loc>')
        self.assertContains(response, '/projects/visible/')
        self.assertNotContains(response, 'Draft Hidden')
        self.assertNotContains(response, 'draft-hidden')

    def test_canonical_absent_without_site_url_and_present_with(self):
        profile = SiteProfile.load()
        profile.name = 'Vignesh K'
        profile.save()
        home = self.client.get(reverse('portfolio:home'))
        self.assertNotContains(home, 'rel="canonical"')

        with override_settings(SITE_URL='https://example.com'):
            home = self.client.get(reverse('portfolio:home'))
            self.assertContains(home, 'rel="canonical" href="https://example.com/"')
            project = Project.objects.create(
                title='Canon Project', description='D', date=date(2026, 1, 1)
            )
            detail = self.client.get(project.get_absolute_url())
            self.assertContains(
                detail, 'rel="canonical" href="https://example.com/projects/canon-project/"'
            )

    def test_custom_404_page(self):
        response = self.client.get(
            '/definitely-not-a-page/', raise_request_exception=False
        )
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertContains(response, 'Back to home', status_code=404)

    def test_custom_500_view_renders_without_debug_info(self):
        from django.test import RequestFactory

        from portfolio.views import server_error

        request = RequestFactory().get('/')
        response = server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, 'Something went wrong', status_code=500)


class AbuseProtectionTests(TestCase):
    def setUp(self):
        cache.clear()
        user_model = get_user_model()
        self.staff = user_model.objects.create_user(
            username='abuse-staff', password='correct-horse-92', is_staff=True
        )
        self.plain = user_model.objects.create_user(
            username='abuse-plain', password='correct-horse-92'
        )

    def _login_post(self, username, password):
        return self.client.post(
            reverse('dashboard:login'),
            {'username': username, 'password': password},
        )

    def test_repeated_failed_logins_lock_temporarily_then_reset(self):
        for _ in range(5):
            response = self._login_post('abuse-staff', 'wrong-password')
            self.assertEqual(response.status_code, 200)
        # Sixth attempt with the CORRECT password is still rejected while locked.
        response = self._login_post('abuse-staff', 'correct-horse-92')
        self.assertContains(response, 'Too many failed sign-in attempts')
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 302)

        # Cooldown expiry (simulated by clearing the lock) restores access.
        cache.clear()
        response = self._login_post('abuse-staff', 'correct-horse-92')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 200)

    def test_successful_login_resets_failure_counter(self):
        for _ in range(4):
            self._login_post('abuse-staff', 'wrong-password')
        self.assertEqual(self._login_post('abuse-staff', 'correct-horse-92').status_code, 302)
        self.client.post(reverse('dashboard:logout'))
        for _ in range(4):
            self._login_post('abuse-staff', 'wrong-password')
        # Counter was reset by the success: not locked yet.
        self.assertEqual(self._login_post('abuse-staff', 'correct-horse-92').status_code, 302)

    def test_unknown_username_gets_same_lockout_without_enumeration(self):
        for _ in range(5):
            self._login_post('no-such-user', 'whatever')
        response = self._login_post('no-such-user', 'whatever')
        self.assertContains(response, 'Too many failed sign-in attempts')

    def test_admin_login_uses_same_throttle(self):
        for _ in range(5):
            self.client.post(
                reverse('admin:login'),
                {'username': 'abuse-staff', 'password': 'wrong-password', 'next': '/admin/'},
            )
        response = self.client.post(
            reverse('admin:login'),
            {'username': 'abuse-staff', 'password': 'correct-horse-92', 'next': '/admin/'},
        )
        self.assertContains(response, 'Too many failed sign-in attempts')

    def test_all_dashboard_routes_require_staff(self):
        urls = [
            reverse('dashboard:overview'),
            reverse('dashboard:message-list'),
            reverse('dashboard:profile'),
            reverse('dashboard:settings'),
            reverse('dashboard:education-list'),
            reverse('dashboard:skills-list'),
            reverse('dashboard:projects-list'),
            reverse('dashboard:certifications-list'),
            reverse('dashboard:internships-list'),
            reverse('dashboard:achievements-list'),
            reverse('dashboard:projects-create'),
            reverse('dashboard:projects-update', args=[999]),
            reverse('dashboard:projects-delete', args=[999]),
        ]
        for url in urls:
            with self.subTest(url=url, who='anonymous'):
                self.client.logout()
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn('/dashboard/login/', response['Location'])
            with self.subTest(url=url, who='non-staff'):
                self.client.force_login(self.plain)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.client.logout()

    def test_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='127.0.0.1')
        client.force_login(self.staff)
        response = client.post(reverse('dashboard:message-mark-read', args=[999]), {})
        self.assertEqual(response.status_code, 403)

    # -- Contact form ---------------------------------------------------------

    def _contact_post(self, **overrides):
        data = {
            'name': 'Visitor', 'email': 'visitor@example.com',
            'subject': 'Hello', 'message': 'A perfectly normal message.', 'company': '',
        }
        data.update(overrides)
        return self.client.post(reverse('portfolio:home'), data)

    def test_honeypot_submission_is_silently_dropped(self):
        response = self._contact_post(company='Spammy McSpamface')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_contact_rate_limit_after_five_messages(self):
        for index in range(5):
            response = self._contact_post(message=f'-legit message number {index}')
            self.assertEqual(response.status_code, 302, response.context)
        self.assertEqual(ContactMessage.objects.count(), 5)

        response = self._contact_post(message='one message too many')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Too many messages from this network')
        self.assertEqual(ContactMessage.objects.count(), 5)

    def test_duplicate_contact_submission_stored_once(self):
        self.assertEqual(self._contact_post().status_code, 302)
        self.assertEqual(self._contact_post().status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_oversized_contact_message_rejected(self):
        response = self._contact_post(message='x' * 5001)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    # -- Upload content validation -------------------------------------------

    def test_fake_certificate_content_rejected_by_magic_check(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:certifications-create'),
            {
                'name': 'Fake Cert', 'issuer': 'Issuer', 'date': '2026-01-01',
                'credential_url': '', 'description': '',
                'certificate_file': SimpleUploadedFile(
                    'fake.pdf', b'not a real pdf at all', content_type='application/pdf'
                ),
                'order': 0,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'does not look like a valid PDF or image')
        self.assertEqual(Certification.objects.count(), 0)

    def test_fake_project_image_content_rejected(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:projects-create'),
            {
                'title': 'Fake Image Project', 'slug': '', 'description': 'D',
                'image': SimpleUploadedFile('x.png', b'PK\x03\x04zip-bytes', content_type='image/png'),
                'technologies': '', 'category': 'software', 'status': 'completed',
                'date': '2026-01-01', 'github_url': '', 'live_demo_url': '',
                'is_published': 'on', 'order': 0,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Project.objects.filter(title='Fake Image Project').exists())

    def test_svg_favicon_rejected_png_accepted(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:settings'),
            {
                'seo_title': '', 'seo_description': '', 'og_title': '', 'og_description': '',
                'favicon': SimpleUploadedFile(
                    'evil.svg', b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
                    content_type='image/svg+xml',
                ),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SVG favicons are not allowed')
        self.assertFalse(SiteProfile.load().favicon)

        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(
                reverse('dashboard:settings'),
                {
                    'seo_title': '', 'seo_description': '', 'og_title': '', 'og_description': '',
                    'favicon': make_image_upload('favicon.png'),
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            self.assertTrue(SiteProfile.load().favicon.name.endswith('.png'))

    def test_traversal_filename_is_sanitized_into_media_root(self):
        self.client.force_login(self.staff)
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            upload = make_image_upload('../../evil.png')
            response = self.client.post(
                reverse('dashboard:projects-create'),
                {
                    'title': 'Traversal Project', 'slug': '', 'description': 'D',
                    'image': upload, 'technologies': '', 'category': 'software',
                    'status': 'completed', 'date': '2026-01-01', 'github_url': '',
                    'live_demo_url': '', 'is_published': 'on', 'order': 0,
                },
            )
            self.assertEqual(response.status_code, 302, response.context)
            project = Project.objects.get(title='Traversal Project')
            stored = os.path.realpath(os.path.join(media_root, project.image.name))
            self.assertTrue(stored.startswith(os.path.realpath(media_root)))
            self.assertNotIn('..', project.image.name.split('/'))


def _use_temp_media(testcase):
    """Point MEDIA_ROOT at a throwaway directory for the rest of a test.

    Prevents dashboard/upload tests from writing junk files into the live
    media/ directory (which previously accumulated orphan test uploads).
    """
    tmp = TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    override = override_settings(MEDIA_ROOT=tmp.name)
    override.enable()
    testcase.addCleanup(override.disable)
    return tmp.name


class ActivityAndLoggingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.staff = user_model.objects.create_user(
            username='activity-staff', password='test-password-123', is_staff=True
        )

    def setUp(self):
        cache.clear()

    def test_create_update_delete_are_logged_with_actor(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('dashboard:skills-create'),
            {'name': 'Logged Skill', 'category': 'programming', 'description': '', 'level': '', 'order': 0},
        )
        self.assertEqual(response.status_code, 302, response.context)
        skill = Skill.objects.get(name='Logged Skill')
        entries = list(ActivityLog.objects.filter(content_type='Skill').order_by('created_at'))
        self.assertEqual([e.action for e in entries], ['create'])
        self.assertEqual(entries[0].object_id, skill.pk)
        self.assertTrue(entries[0].object_label.startswith('Logged Skill'))
        self.assertEqual(entries[0].user, self.staff)

        self.client.post(
            reverse('dashboard:skills-update', args=[skill.pk]),
            {'name': 'Logged Skill v2', 'category': 'programming', 'description': '', 'level': '', 'order': 0},
        )
        self.client.post(reverse('dashboard:skills-delete', args=[skill.pk]))
        actions = list(
            ActivityLog.objects.filter(content_type='Skill').order_by('created_at').values_list('action', flat=True)
        )
        self.assertEqual(actions, ['create', 'update', 'delete'])

    def test_profile_and_settings_changes_are_logged(self):
        self.client.force_login(self.staff)
        self.client.post(
            reverse('dashboard:profile'),
            {
                'name': 'Vignesh K', 'headline': 'ECE', 'intro': '', 'about': '',
                'location': '', 'tagline': '', 'motto': '', 'chip_label': '',
                'hero_badge_1': '', 'hero_badge_2': '', 'hero_badge_3': '',
                'highlights': '', 'cta_title': '', 'cta_text': '', 'email': '',
                'phone': '', 'github_url': '', 'linkedin_url': '', 'other_url': '',
                'other_url_label': '',
            },
        )
        self.client.post(
            reverse('dashboard:settings'),
            {'seo_title': 'Logged SEO', 'seo_description': '', 'og_title': '', 'og_description': ''},
        )
        labels = list(
            ActivityLog.objects.filter(content_type='SiteProfile').order_by('created_at').values_list('object_label', flat=True)
        )
        self.assertEqual(labels, ['Profile', 'Website settings'])

    def test_failed_login_and_lockout_are_logged_without_password(self):
        with self.assertLogs('portfolio.security', level='WARNING') as captured:
            for _ in range(5):
                self.client.post(
                    reverse('dashboard:login'),
                    {'username': 'activity-staff', 'password': 'wrong-secret-value'},
                )
            self.client.post(
                reverse('dashboard:login'),
                {'username': 'activity-staff', 'password': 'wrong-secret-value'},
            )
        output = '\n'.join(captured.output)
        self.assertIn('login_failed', output)
        self.assertIn('login_locked', output)
        self.assertNotIn('wrong-secret-value', output)

    def test_honeypot_drop_is_logged_without_message_content(self):
        with self.assertLogs('portfolio.security', level='WARNING') as captured:
            self.client.post(
                reverse('portfolio:home'),
                {
                    'name': 'Bot', 'email': 'bot@example.com', 'subject': 'x',
                    'message': 'UNIQUE-BODY-TEXT-12345', 'company': 'filled-by-bot',
                },
            )
        output = '\n'.join(captured.output)
        self.assertIn('contact_honeypot_drop', output)
        self.assertNotIn('UNIQUE-BODY-TEXT-12345', output)

    def test_upload_rejection_is_logged(self):
        self.client.force_login(self.staff)
        with self.assertLogs('portfolio.security', level='WARNING') as captured:
            self.client.post(
                reverse('dashboard:certifications-create'),
                {
                    'name': 'Logged Reject', 'issuer': 'I', 'date': '2026-01-01',
                    'credential_url': '', 'description': '',
                    'certificate_file': SimpleUploadedFile('fake.pdf', b'not a pdf', content_type='application/pdf'),
                    'order': 0,
                },
            )
        self.assertIn('upload_rejected', '\n'.join(captured.output))


class FaviconTests(TestCase):
    def test_favicon_ico_redirects_to_svg_icon(self):
        response = self.client.get('/favicon.ico')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], '/static/favicon.svg')


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_superuser(
            username='owner', email='owner@example.com', password='test-password-123'
        )

    def test_admin_requires_login(self):
        response = self.client.get(reverse('admin:index'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('admin:login'), response['Location'])

    def test_admin_login_page_renders(self):
        response = self.client.get(reverse('admin:login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Portfolio Admin')

    def test_all_content_changelists_open_for_superuser(self):
        self.client.force_login(self.owner)
        for model_name in (
            'project',
            'skill',
            'education',
            'certification',
            'internship',
            'achievement',
            'contactmessage',
        ):
            url = reverse(f'admin:portfolio_{model_name}_changelist')
            with self.subTest(model=model_name):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_project_add_page_opens(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('admin:portfolio_project_add'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="title"')

    def test_profile_changelist_redirects_to_single_edit_page(self):
        self.client.force_login(self.owner)
        changelist = reverse('admin:portfolio_siteprofile_changelist')
        change = reverse('admin:portfolio_siteprofile_change', args=[1])
        response = self.client.get(changelist)
        self.assertRedirects(response, change)
        self.assertEqual(self.client.get(change).status_code, 200)

    def test_adding_project_through_admin_form(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse('admin:portfolio_project_add'),
            {
                'title': 'Admin Created Project',
                'slug': 'admin-created-project',
                'description': 'Created through the admin form.',
                'technologies': 'C, KiCad',
                'category': Project.Category.ELECTRONICS,
                'status': Project.Status.COMPLETED,
                'date': '2025-04-01',
                'order': 0,
                'is_featured': 'on',
                'is_published': 'on',
                'github_url': '',
                'live_demo_url': '',
            },
        )
        self.assertEqual(response.status_code, 302)
        project = Project.objects.get(title='Admin Created Project')
        self.assertTrue(project.is_published)

        home = self.client.get(reverse('portfolio:home'))
        self.assertContains(home, 'Admin Created Project')
