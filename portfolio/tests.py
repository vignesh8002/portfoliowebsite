from datetime import date
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import (
    Achievement,
    Certification,
    Education,
    Internship,
    Project,
    SiteProfile,
    Skill,
)


def make_image_upload(name='diagram.png', size=(32, 32)):
    """Return a valid in-memory PNG upload for ImageField tests."""
    buffer = BytesIO()
    Image.new('RGB', size, 'navy').save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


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
        self.assertEqual(labels, ['Projects', 'Contact'])

    def test_empty_nav_contains_only_contact(self):
        response = self.client.get(reverse('portfolio:home'))
        self.assertEqual(response.context['nav_items'], [{'id': 'contact', 'label': 'Contact'}])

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
