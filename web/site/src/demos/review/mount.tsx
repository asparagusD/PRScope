import { createRoot } from 'react-dom/client';
import { ReviewDemo } from './ReviewDemo';

export function mount(root: HTMLElement, theme: 'light' | 'dark'): void {
  createRoot(root).render(<ReviewDemo theme={theme} />);
}
