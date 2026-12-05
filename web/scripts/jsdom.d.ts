// The part of jsdom (a dev dependency, used by Vitest) that site-facts.mjs uses. jsdom ships no
// types; this declares only the constructor and the window, instead of adding @types/jsdom.
declare module 'jsdom' {
  export class JSDOM {
    constructor(html: string);
    readonly window: Window & typeof globalThis;
  }
}
