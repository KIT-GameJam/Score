import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './app';

describe('night mode', () => {
  const root = document.documentElement;
  let system: EventTarget & { matches: boolean };

  beforeEach(() => {
    system = Object.assign(new EventTarget(), { matches: false });
    vi.stubGlobal('matchMedia', () => system);
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    delete root.dataset['theme'];
    localStorage.removeItem('score-theme');
  });

  function header() {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const toggle: HTMLButtonElement = fixture.nativeElement.querySelector('button.theme');
    return { fixture, toggle };
  }

  it('respects a saved choice when the system appearance changes', () => {
    // The head script applies the browser preference before Angular starts.
    root.dataset['theme'] = 'light';
    const { fixture, toggle } = header();
    system.matches = true;
    system.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-pressed')).toBe('false');
    toggle.click();
    expect(localStorage.getItem('score-theme')).toBe('dark');
    expect(root.dataset['theme']).toBe('dark');
  });

  it('follows changes in other tabs and returns to the device setting on removal', () => {
    const { fixture, toggle } = header();
    function change(key: string, newValue: string | null) {
      window.dispatchEvent(new StorageEvent('storage', { key, newValue }));
      fixture.detectChanges();
    }
    change('score-theme', 'dark');
    change('theme', 'light'); // Django admin has a separate preference.
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    change('score-theme', null);
    expect(toggle.getAttribute('aria-pressed')).toBe('false');
    expect(root.dataset['theme']).toBeUndefined();
  });

  it('can switch modes when storage is disabled', () => {
    const { fixture, toggle } = header();
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Storage blocked', 'SecurityError');
    });
    toggle.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    expect(root.dataset['theme']).toBe('dark');
    toggle.click();
    expect(root.dataset['theme']).toBe('light');
  });
});
