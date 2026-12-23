"""Create a timestamped backup archive (Phase 4D).

Contents: a consistent SQLite snapshot (via the sqlite3 backup API, safe
while the server runs), the full media/ tree, and an env-var *manifest*
(variable names only — secret values are NEVER written into the archive;
store .env separately, encrypted, in your password manager).

Usage:  .venv\Scripts\python.exe scripts\backup.py
Output: backups/portfolio-YYYYMMDD-HHMMSS.zip  (folder is git-ignored)

Restore: stop the server, unzip db.sqlite3 + media/ over the project
(keep a copy of the current db first), optionally restore .env from your
secret store, then run: python manage.py migrate && python manage.py check
"""

import os
import sqlite3
import sys
import zipfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUPS_DIR = BASE_DIR / 'backups'


def env_var_names():
    names = []
    env_path = BASE_DIR / '.env'
    if env_path.is_file():
        for line in env_path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                names.append(line.split('=', 1)[0].strip())
    return names


def main():
    BACKUPS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    archive_path = BACKUPS_DIR / f'portfolio-{stamp}.zip'
    db_path = BASE_DIR / 'db.sqlite3'
    media_root = BASE_DIR / 'media'

    tmp_db = BACKUPS_DIR / f'.backup-tmp-{stamp}.sqlite3'
    try:
        source = sqlite3.connect(f'file:{db_path}?mode=ro', uri=True)
        dest = sqlite3.connect(tmp_db)
        source.backup(dest)
        dest.close()
        source.close()

        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.write(tmp_db, 'db.sqlite3')
            file_count = 0
            if media_root.is_dir():
                for path in sorted(media_root.rglob('*')):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(BASE_DIR)))
                        file_count += 1
            manifest = (
                'Portfolio backup manifest (values intentionally excluded)\n'
                f'created: {stamp}\n'
                'Restore .env values from your secret store.\n'
                'Environment variables present in .env:\n'
                + ''.join(f'{name}\n' for name in env_var_names())
            )
            archive.writestr('env-manifest.txt', manifest)
    finally:
        tmp_db.unlink(missing_ok=True)

    print(f'Created {archive_path} (media files: {file_count})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
