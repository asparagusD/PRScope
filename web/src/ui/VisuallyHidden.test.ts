import { render, screen } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { expect, test } from 'vitest';
import VisuallyHidden from './VisuallyHidden.svelte';

test('renders its text for assistive technology inside a clipped span', () => {
  const children = createRawSnippet(() => ({ render: () => '<span>High</span>' }));
  render(VisuallyHidden, { children });
  const text = screen.getByText('High');
  expect(text).toBeInTheDocument();
  expect(text.parentElement).toHaveClass('visually-hidden');
});
