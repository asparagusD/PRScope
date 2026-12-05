/// <reference types="@testing-library/jest-dom/vitest" />
// astro check type-checks site tests without the workspace tsconfig, so the matchers are
// declared here.
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import CopyButton from './CopyButton.svelte';

const FILE = 'name: PRScope analyze\non:\n  pull_request:\n';

// The page's tokens set how long "Copied" stays; jsdom loads no stylesheet, so set it here.
beforeEach(() => document.documentElement.style.setProperty('--duration-copy-hold', '1600ms'));
afterEach(() => document.documentElement.style.removeProperty('--duration-copy-hold'));

describe('CopyButton', () => {
  test('copies the whole file by keyboard and says so', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    render(CopyButton, { text: FILE, what: 'prscope-analyze.yml' });
    const button = screen.getByRole('button', { name: 'Copy prscope-analyze.yml' });
    await user.tab();
    expect(button).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(writeText).toHaveBeenCalledWith(FILE);
    expect(await screen.findByText('Copied prscope-analyze.yml.')).toHaveAttribute(
      'role',
      'status',
    );
    expect(button).toHaveAttribute('data-status', 'copied');
    await user.keyboard(' ');
    expect(writeText).toHaveBeenCalledTimes(2);
    writeText.mockRestore();
  });

  test('a refused clipboard says to select the text instead', async () => {
    const user = userEvent.setup();
    const writeText = vi
      .spyOn(navigator.clipboard, 'writeText')
      .mockRejectedValue(new Error('denied'));
    render(CopyButton, { text: FILE, what: 'prscope.yml' });
    await user.click(screen.getByRole('button', { name: 'Copy prscope.yml' }));
    expect(await screen.findByRole('status')).toBeInTheDocument();
    await vi.waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent('Copy failed: select the text instead.'),
    );
    writeText.mockRestore();
  });
});
