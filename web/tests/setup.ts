import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/svelte';
import { afterEach } from 'vitest';

// Vitest globals are off, so Testing Library cannot unmount on its own between tests.
afterEach(() => cleanup());
