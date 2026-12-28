"""Read-only dispatch check. Run from the management checkout with Python 3."""
import re
import subprocess
from pathlib import Path

def check(board, heads):
    section = board.split('## Current dispatch\n', 1)[1].split('### Product direction', 1)[0]
    seen = set()
    rows = []
    for line in section.splitlines():
        if not line.startswith('| SW-'):
            continue
        task, state, branch, expected, action = map(str.strip, line.strip('|').split('|'))
        if (task in seen or branch in seen or not re.fullmatch('gemini/sw-' + task[3:] + '-[a-z0-9-]+', branch)
                or not re.fullmatch('[a-f0-9]{40}', expected)):
            raise ValueError(task)
        seen.update([task, branch])
        actual = heads.get('refs/heads/' + branch)
        if not actual:
            state = 'MISSING'
        elif actual != expected:
            state = 'REVIEW CHANGED HEAD'
        elif state not in ('READY','REVISE','HOLD','PREVIEW','DONE','REVIEW'):
            state = 'HOLD'
        rows.append((task, state, actual or '-', action))
    if not rows:
        raise ValueError('No dispatch rows')
    return rows

if __name__ == '__main__':
    board = Path(__file__).resolve().with_name('BACKLOG.md').read_text(encoding='utf8')
    raw = subprocess.check_output(['git','ls-remote','--heads','origin','refs/heads/gemini/*'], text=True, timeout=30)
    for row in check(board, {ref:sha for sha, ref in map(str.split, raw.splitlines())}):
        print(*row)
