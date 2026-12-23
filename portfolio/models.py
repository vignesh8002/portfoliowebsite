"""Database models for the portfolio site.

All public content is stored here and edited through the Django admin.
Every optional field starts empty: nothing is presented as fact until the
owner adds it.
"""

from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

MAX_IMAGE_SIZE_MB = 5


def make_unique_slug(model, title, max_length, instance_pk=None):
    """Build a URL-safe slug from ``title`` that is unique for ``model``."""
    base = slugify(title)[: max_length - 4] or 'project'
    slug = base
    suffix = 2
    existing = model.objects.exclude(pk=instance_pk)
    while existing.filter(slug=slug).exists():
        slug = f'{base}-{suffix}'
        suffix += 1
    return slug


class OrderedModel(models.Model):
    """Shared manual ordering: lower numbers appear first on the site."""

    order = models.PositiveIntegerField(
        default=0,
        help_text='Display order. Lower numbers appear first.',
    )

    class Meta:
        abstract = True


class SiteProfile(models.Model):
    """Single-row model holding the owner's identity, about text and contact details."""

    name = models.CharField(max_length=120, blank=True)
    headline = models.CharField(
        max_length=200,
        blank=True,
        help_text='One-line professional headline shown under your name.',
    )
    intro = models.TextField(
        blank=True,
        help_text='Short introduction shown in the hero section.',
    )
    about = models.TextField(
        blank=True,
        help_text='Background, current studies, interests and direction for the About section.',
    )
    location = models.CharField(max_length=120, blank=True)

    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    github_url = models.URLField(blank=True, verbose_name='GitHub URL')
    linkedin_url = models.URLField(blank=True, verbose_name='LinkedIn URL')
    other_url = models.URLField(blank=True, verbose_name='Other profile URL')
    other_url_label = models.CharField(
        max_length=60,
        blank=True,
        help_text='Link text for the other profile URL, e.g. "LeetCode".',
    )

    resume = models.FileField(
        upload_to='resume/',
        blank=True,
        validators=[FileExtensionValidator(['pdf', 'doc', 'docx'])],
        help_text='PDF or Word document offered as a download on the site.',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'site profile'
        verbose_name_plural = 'site profile'

    def save(self, *args, **kwargs):
        # Guarantee a single row: the profile always lives at primary key 1.
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        profile, _ = cls.objects.get_or_create(pk=1)
        return profile

    def __str__(self):
        return self.name or 'Site profile'


class Project(OrderedModel):
    class Category(models.TextChoices):
        EMBEDDED = 'embedded', 'Embedded Systems'
        ELECTRONICS = 'electronics', 'Electronics & Hardware'
        SOFTWARE = 'software', 'Software'
        AI_ML = 'ai_ml', 'AI / ML'
        DESIGN = 'design', 'Design'
        OTHER = 'other', 'Other'

    class Status(models.TextChoices):
        COMPLETED = 'completed', 'Completed'
        IN_PROGRESS = 'in_progress', 'In progress'
        PLANNED = 'planned', 'Planned'

    title = models.CharField(max_length=150)
    slug = models.SlugField(
        max_length=170,
        unique=True,
        blank=True,
        help_text='URL part, generated from the title. Edit only if needed.',
    )
    description = models.TextField(
        help_text='What the project is, the problem it solves, and what you built.',
    )
    image = models.ImageField(
        upload_to='projects/',
        blank=True,
        help_text=f'Screenshot, photo or diagram (max {MAX_IMAGE_SIZE_MB} MB).',
    )
    technologies = models.CharField(
        max_length=250,
        blank=True,
        help_text='Comma-separated, e.g. C, STM32, KiCad.',
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )
    github_url = models.URLField(blank=True, verbose_name='GitHub URL')
    live_demo_url = models.URLField(blank=True, verbose_name='Live demo URL')
    date = models.DateField(
        help_text='Completion date, or the date work started for ongoing projects.',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.COMPLETED,
    )
    is_featured = models.BooleanField(
        default=False,
        help_text='Featured projects are highlighted at the top of the list.',
    )
    is_published = models.BooleanField(
        default=True,
        help_text='Unpublish to hide this project from the public site.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', '-date', 'title']

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.image and self.image.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise ValidationError(
                {'image': f'Image must be {MAX_IMAGE_SIZE_MB} MB or smaller.'}
            )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = make_unique_slug(
                Project,
                self.title,
                self._meta.get_field('slug').max_length,
                self.pk,
            )
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('portfolio:project_detail', args=[self.slug])

    @property
    def tech_list(self):
        """Return the comma-separated technologies as a clean list."""
        return [item.strip() for item in self.technologies.split(',') if item.strip()]


class Skill(OrderedModel):
    class Category(models.TextChoices):
        PROGRAMMING = 'programming', 'Programming'
        ELECTRONICS = 'electronics', 'Electronics & Hardware'
        EMBEDDED = 'embedded', 'Embedded Systems'
        SOFTWARE = 'software', 'Software & Tools'
        AI_ML = 'ai_ml', 'AI / ML'
        DESIGN = 'design', 'Design'

    name = models.CharField(max_length=80)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.PROGRAMMING,
    )
    description = models.CharField(
        max_length=250,
        blank=True,
        help_text='Optional short note, e.g. "used in two course projects".',
    )
    level = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text='Optional, 1-100. Leave blank to show the skill without a level.',
    )

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return f'{self.name} ({self.get_category_display()})'


class Education(OrderedModel):
    degree = models.CharField(
        max_length=150,
        help_text='e.g. "B.Tech in Electronics and Communication Engineering".',
    )
    institution = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField(
        blank=True,
        null=True,
        help_text='Leave blank if this is ongoing (shown as "Present").',
    )
    description = models.TextField(
        blank=True,
        help_text='Optional: relevant coursework, focus areas or notes.',
    )

    class Meta:
        ordering = ['order', '-start_date']
        verbose_name_plural = 'education'

    def __str__(self):
        return f'{self.degree} - {self.institution}'


class Certification(OrderedModel):
    name = models.CharField(max_length=150)
    issuer = models.CharField(max_length=150, blank=True)
    date = models.DateField(blank=True, null=True)
    credential_url = models.URLField(
        blank=True,
        verbose_name='Credential URL',
        help_text='Link to verify the certificate, if one exists.',
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['order', '-date', 'name']

    def __str__(self):
        return self.name


class Internship(OrderedModel):
    role = models.CharField(max_length=150)
    organization = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField(
        blank=True,
        null=True,
        help_text='Leave blank if this is ongoing (shown as "Present").',
    )
    description = models.TextField(
        help_text='What you worked on and what you learned.',
    )

    class Meta:
        ordering = ['order', '-start_date']

    def __str__(self):
        return f'{self.role} at {self.organization}'


class Achievement(OrderedModel):
    title = models.CharField(max_length=150)
    date = models.DateField(blank=True, null=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['order', '-date', 'title']

    def __str__(self):
        return self.title
