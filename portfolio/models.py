"""Database models for the portfolio site.

All public content is stored here and edited through the Django admin.
Every optional field starts empty: nothing is presented as fact until the
owner adds it.
"""

import logging

from django.conf import settings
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
CERTIFICATE_EXTENSIONS = ['pdf', 'jpg', 'jpeg', 'png']

logger = logging.getLogger('portfolio.security')


def _upload_head(upload, size=16):
    """Read the first bytes of an uncommitted upload, restoring the cursor."""
    try:
        upload.seek(0)
        head = upload.read(size)
        upload.seek(0)
        return head
    except Exception:  # noqa: BLE001 - unreadable upload fails validation below
        return b''


def _is_new_upload(upload):
    return bool(upload) and not getattr(upload, '_committed', True)


def _document_magic_ok(head):
    return head.startswith(b'%PDF') or head[:2] == b'PK' or head.startswith(b'\xff\xd8\xff') or head.startswith(b'\x89PNG')


def _image_magic_ok(head):
    if head.startswith(b'\xff\xd8\xff') or head.startswith(b'\x89PNG'):
        return True
    return head[:4] == b'RIFF' and head[8:12] == b'WEBP'


def validate_certificate_size(instance):
    """Raise a field error when an uploaded certificate exceeds the size limit
    or its actual content does not match a PDF/image signature."""
    upload = getattr(instance, 'certificate_file', None)
    if upload and upload.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
        logger.warning('upload_rejected field=certificate_file reason=too_large model=%s', type(instance).__name__)
        raise ValidationError(
            {'certificate_file': f'Certificate must be {MAX_IMAGE_SIZE_MB} MB or smaller.'}
        )
    if _is_new_upload(upload) and not _document_magic_ok(_upload_head(upload)):
        logger.warning('upload_rejected field=certificate_file reason=bad_content model=%s', type(instance).__name__)
        raise ValidationError(
            {'certificate_file': 'This file does not look like a valid PDF or image. Please upload a real certificate file.'}
        )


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
        validators=[FileExtensionValidator(['pdf', 'docx'])],
        help_text='PDF or Word document offered as a download on the site (max 5 MB).',
    )

    # Phase 3: dashboard-managed hero/showcase copy (blank = template defaults).
    photo = models.ImageField(
        upload_to='profile/',
        blank=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
        help_text='Profile photograph (JPG/PNG/WebP, max 5 MB) shown in the hero and About card.',
    )
    tagline = models.CharField(
        max_length=120, blank=True,
        help_text='Hero tagline under the headline. Leave blank for the default.',
    )
    motto = models.CharField(
        max_length=80, blank=True,
        help_text='Short motto in the hero (e.g. “Build • Learn • Grow”). Leave blank for the default.',
    )
    chip_label = models.CharField(
        max_length=20, blank=True,
        help_text='Text on the hero 3D chip (default “ECE”).',
    )
    hero_badge_1 = models.CharField(max_length=60, blank=True, help_text='First floating hero badge (default “Embedded Systems”).')
    hero_badge_2 = models.CharField(max_length=60, blank=True, help_text='Second floating hero badge (default “Digital Circuits”).')
    hero_badge_3 = models.CharField(max_length=60, blank=True, help_text='Third floating hero badge (default “AI for Engineering”).')
    highlights = models.TextField(
        blank=True,
        help_text='Highlight lines shown in the About card — one per line.',
    )
    cta_title = models.CharField(
        max_length=80, blank=True,
        help_text='Showcase call-to-action heading. Leave blank for the default.',
    )
    cta_text = models.CharField(
        max_length=200, blank=True,
        help_text='Showcase call-to-action text. Leave blank for the default.',
    )

    # Phase 3: SEO settings (blank = sensible public-site defaults).
    seo_title = models.CharField(max_length=160, blank=True, help_text='Browser title for the home page. Leave blank to use name + headline.')
    seo_description = models.CharField(max_length=320, blank=True, help_text='Meta description for the home page. Leave blank to auto-generate.')
    og_title = models.CharField(max_length=160, blank=True, help_text='Open Graph title. Leave blank to fall back to the SEO/browser title.')
    og_description = models.CharField(max_length=320, blank=True, help_text='Open Graph description. Leave blank to fall back to the meta description.')
    og_image = models.ImageField(
        upload_to='seo/', blank=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
        help_text='Open Graph share image (1200×630 recommended, max 5 MB).',
    )
    favicon = models.FileField(
        upload_to='favicon/', blank=True,
        validators=[FileExtensionValidator(['svg', 'ico', 'png'])],
        help_text='Custom favicon (SVG/ICO/PNG). Leave blank for the default icon.',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'site profile'
        verbose_name_plural = 'site profile'

    def clean(self):
        super().clean()
        for field_name in ('photo', 'og_image'):
            upload = getattr(self, field_name, None)
            if upload and upload.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
                raise ValidationError(
                    {field_name: f'Image must be {MAX_IMAGE_SIZE_MB} MB or smaller.'}
                )
            if _is_new_upload(upload) and not _image_magic_ok(_upload_head(upload)):
                raise ValidationError(
                    {field_name: 'This file does not look like a valid JPG, PNG or WebP image.'}
                )
        if self.resume and self.resume.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise ValidationError(
                {'resume': f'Resume must be {MAX_IMAGE_SIZE_MB} MB or smaller.'}
            )
        if _is_new_upload(self.resume):
            head = _upload_head(self.resume)
            if not (head.startswith(b'%PDF') or head[:2] == b'PK'):
                raise ValidationError(
                    {'resume': 'This file does not look like a valid PDF or DOCX document.'}
                )
        if self.favicon:
            if self.favicon.name.lower().endswith('.svg'):
                raise ValidationError(
                    {'favicon': 'SVG favicons are not allowed (script risk when served inline). Upload an ICO or PNG instead.'}
                )
            if self.favicon.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
                raise ValidationError(
                    {'favicon': f'Favicon must be {MAX_IMAGE_SIZE_MB} MB or smaller.'}
                )
            if _is_new_upload(self.favicon):
                head = _upload_head(self.favicon)
                if not (head.startswith(b'\x89PNG') or head[:4] in (b'\x00\x00\x01\x00', b'\x00\x00\x02\x00')):
                    raise ValidationError(
                        {'favicon': 'This file does not look like a valid PNG or ICO favicon.'}
                    )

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
        if _is_new_upload(self.image) and not _image_magic_ok(_upload_head(self.image)):
            raise ValidationError(
                {'image': 'This file does not look like a valid JPG, PNG or WebP image.'}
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
    certificate_file = models.FileField(
        upload_to='certificates/',
        blank=True,
        validators=[FileExtensionValidator(CERTIFICATE_EXTENSIONS)],
        help_text='Certificate document or image (PDF/JPG/PNG, max 5 MB) shown in the on-site viewer.',
    )

    class Meta:
        ordering = ['order', '-date', 'name']
        verbose_name_plural = 'certifications'

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        validate_certificate_size(self)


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
    certificate_file = models.FileField(
        upload_to='certificates/',
        blank=True,
        validators=[FileExtensionValidator(CERTIFICATE_EXTENSIONS)],
        help_text='Internship certificate (PDF/JPG/PNG, max 5 MB) shown in the on-site viewer.',
    )

    class Meta:
        ordering = ['order', '-start_date']

    def __str__(self):
        return f'{self.role} at {self.organization}'

    def clean(self):
        super().clean()
        validate_certificate_size(self)


class Achievement(OrderedModel):
    title = models.CharField(max_length=150)
    date = models.DateField(blank=True, null=True)
    description = models.TextField(blank=True)
    certificate_file = models.FileField(
        upload_to='certificates/',
        blank=True,
        validators=[FileExtensionValidator(CERTIFICATE_EXTENSIONS)],
        help_text='Achievement certificate (PDF/JPG/PNG, max 5 MB) shown in the on-site viewer.',
    )

    class Meta:
        ordering = ['order', '-date', 'title']

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        validate_certificate_size(self)


class ContactMessage(models.Model):
    """A message submitted through the public contact form; read in admin."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=150, blank=True)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} <{self.email}>'


class ActivityLog(models.Model):
    """Append-only audit trail of dashboard content changes (Phase 4D).

    Stores who did what to which record — never file contents, credentials,
    or contact-message bodies.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs',
    )
    action = models.CharField(max_length=40)  # create / update / delete
    content_type = models.CharField(max_length=80)  # model class name, e.g. 'Project'
    object_id = models.PositiveIntegerField(null=True, blank=True)
    object_label = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        who = self.user.username if self.user else '?'
        return f'{self.action} {self.content_type}#{self.object_id} by {who}'
