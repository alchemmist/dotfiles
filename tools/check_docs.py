"""Check simple inline local Markdown links and reachability in the wiki."""
import posixpath
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
START = 'docs/README.md'
REQUIRED = {'AGENTS.md', START, 'docs/entities.md', 'docs/symptoms.md', 'docs/maintenance.md'}


def check(root, files):
    pages = {p for p in files if p.startswith('docs/') and p.endswith('.md')} | {'AGENTS.md'}
    errors = [f'missing {p}' for p in REQUIRED if p not in files]
    graph = {}
    headings = {}
    refs = []
    for page in sorted(pages & files):
        graph[page] = set()
        headings[page] = set()
        fence = None
        for number, line in enumerate((root / page).read_text(encoding='utf8').splitlines(), 1):
            if fence:
                if len(line.strip()) >= len(fence) and set(line.strip()) == {fence[0]}:
                    fence = None
                continue
            if match := re.match(r'^\s*(`{3,}|~{3,})', line):
                fence = match[1]
                continue
            if title := re.match(r'^#{1,6}\s+(.+)', line):
                slug = re.sub(r'[^\w -]', '', title[1].strip().lower()).replace(' ', '-')
                headings[page].add(slug)
            for link in re.findall(r'\[[^\]]*\]\(([^\s()]+)\)', re.sub(r'`[^`]*`', '', line)):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(page), unquote(url.path))) if url.path else page
                graph[page].add(target)
                refs.append((f'{page}:{number}', target, unquote(url.fragment)))
    for where, target, anchor in refs:
        if target not in files and not any(p.startswith(target + '/') for p in files):
            errors.append(f'{where}: unknown path {target}')
        elif anchor and target in headings and anchor not in headings[target]:
            errors.append(f'{where}: unknown heading {target}#{anchor}')
    if 'AGENTS.md' in graph and START not in graph['AGENTS.md']:
        errors.append('AGENTS.md: link directly to ' + START)
    seen = set()
    todo = [START]
    while todo:
        page = todo.pop()
        if page not in seen:
            seen.add(page)
            todo.extend(graph.get(page, ()))
    return errors + [f'unreachable: {p}' for p in sorted(pages - seen - {'AGENTS.md'})]


if __name__ == '__main__':
    paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    errors = check(ROOT, {p for p in paths if p and ((ROOT / p).exists() or (ROOT / p).is_symlink())})
    for error in errors:
        print(error)
    raise SystemExit(bool(errors))
