from pathlib import Path

root = Path('backend/app/ai')
changed = []
for path in root.rglob('*.py'):
    text = path.read_text(encoding='utf-8')
    rel = path.relative_to(root)
    depth = len(rel.parts) - 1
    if depth == 0:
        new = text.replace('from ai.', 'from .').replace('import ai.', 'import .')
    else:
        prefix = '.' * (depth + 1)
        new = text.replace('from ai.', f'from {prefix}').replace('import ai.', f'import {prefix}')
    if new != text:
        path.write_text(new, encoding='utf-8')
        changed.append(str(path))

print(f'Updated {len(changed)} files:')
for c in changed:
    print(' -', c)
