"""Attach certificate files to portfolio records and ensure the Electrocom record.

Drop the certificate PDFs/images into media/certificates/ using the filenames
listed below, then run:  .venv\\Scripts\\python.exe attach_certificates.py
Files already attached are skipped; missing files are reported, not fatal.
You can also upload files per record in Django Admin instead of using this script.
"""

import os
import shutil
from datetime import date

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'portfolio_project.settings')

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402

from portfolio.models import Achievement, Certification, Internship  # noqa: E402

CERT_DIR = os.path.join(settings.MEDIA_ROOT, 'certificates')
TEMP_NPTEL = r'C:\Users\vigne\AppData\Local\Temp\opencode\nptel.png'

# (label, model, lookup, candidate filenames inside media/certificates/)
ATTACHMENTS = [
    (
        'NPTEL Digital Circuits',
        Certification,
        {'name': 'Digital Circuits'},
        ['nptel-digital-circuits.pdf', 'nptel-digital-circuits.png', 'nptel-digital-circuits.jpg'],
    ),
    (
        'NIELIT Embedded for Beginners',
        Certification,
        {'name': 'Embedded for Beginners'},
        ['nielit-embedded-for-beginners.pdf', 'nielit-embedded-for-beginners.png', 'nielit-embedded-for-beginners.jpg'],
    ),
    (
        'CodeAlpha Python Internship',
        Internship,
        {'organization': 'CodeAlpha'},
        ['codealpha-python-internship.pdf', 'codealpha-python-internship.png', 'codealpha-python-internship.jpg'],
    ),
    (
        'Electrocom Engineers Internship',
        Internship,
        {'organization': 'Electrocom Engineers'},
        ['electrocom-engineers-internship.pdf', 'electrocom-engineers-internship.png', 'electrocom-engineers-internship.jpg'],
    ),
    (
        'SIH Internal Hackathon 2026',
        Achievement,
        {'title__startswith': 'Smart India Internal Hackathon'},
        ['sih-internal-hackathon-2026.pdf', 'sih-internal-hackathon-2026.png', 'sih-internal-hackathon-2026.jpg'],
    ),
    (
        'Dream2Reality Idea Competition 2026',
        Achievement,
        {'title__startswith': 'Dream2Reality'},
        ['dream2reality-idea-competition.pdf', 'dream2reality-idea-competition.png', 'dream2reality-idea-competition.jpg'],
    ),
]


def ensure_electrocom_internship():
    internship, created = Internship.objects.get_or_create(
        role='Electrical Internship',
        organization='Electrocom Engineers',
        defaults={
            'start_date': date(2026, 8, 1),
            'end_date': date(2026, 8, 30),
            'description': (
                'Completed a curriculum internship in the Electrical Service Department at '
                'Electrocom Engineers, Saligramam, Chennai (01–30 August 2026) under the '
                'supervision of M.S. Muraleedharan, Technical – Head. Registration No. 110725106117.'
            ),
        },
    )
    print(('Created' if created else 'Exists') + f': Electrocom internship (pk={internship.pk})')
    return internship


def main():
    os.makedirs(CERT_DIR, exist_ok=True)
    # The NPTEL certificate image already exists in the temp folder from earlier work.
    nptel_dest = os.path.join(CERT_DIR, 'nptel-digital-circuits.png')
    if not os.path.exists(nptel_dest) and os.path.exists(TEMP_NPTEL):
        shutil.copyfile(TEMP_NPTEL, nptel_dest)
        print(f'Copied NPTEL image to {nptel_dest}')

    ensure_electrocom_internship()

    for label, model, lookup, candidates in ATTACHMENTS:
        record = model.objects.filter(**lookup).first()
        if record is None:
            print(f'SKIP {label}: record not found')
            continue
        if record.certificate_file:
            print(f'OK   {label}: already attached ({record.certificate_file.name})')
            continue
        found = next(
            (name for name in candidates if os.path.exists(os.path.join(CERT_DIR, name))),
            None,
        )
        if not found:
            print(f'MISS {label}: expected one of {candidates} in {CERT_DIR}')
            continue
        record.certificate_file.name = f'certificates/{found}'
        record.save(update_fields=['certificate_file'])
        print(f'OK   {label}: attached certificates/{found}')


if __name__ == '__main__':
    main()
