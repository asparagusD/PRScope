// Copy for the docs' code samples: the only script a docs page runs besides the theme switch.
// It shows each Copy button (they are rendered hidden, so without JavaScript none appears),
// copies its sample's text, and says so in the status beside it for the copy hold.

function holdMs(): number {
  const value = getComputedStyle(document.documentElement).getPropertyValue('--duration-copy-hold');
  const ms = Number.parseFloat(value);
  if (!Number.isFinite(ms)) return 0;
  return value.trim().endsWith('ms') ? ms : ms * 1000;
}

export function enableCopy(root: ParentNode): void {
  for (const button of root.querySelectorAll<HTMLButtonElement>('button.copy-code')) {
    const pre = root.querySelector<HTMLElement>(`pre[data-code="${button.dataset['copy']}"]`);
    const status = button.parentElement?.querySelector<HTMLElement>('.copy-status');
    if (!pre || !status) continue;
    let timer: ReturnType<typeof setTimeout> | undefined;
    button.hidden = false;
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      try {
        await navigator.clipboard.writeText(pre.textContent ?? '');
        status.textContent = 'Copied.';
        button.dataset['status'] = 'copied';
      } catch {
        status.textContent = 'Copy failed: select the text instead.';
        button.dataset['status'] = 'failed';
      }
      timer = setTimeout(() => {
        status.textContent = '';
        delete button.dataset['status'];
      }, holdMs());
    });
  }
}
