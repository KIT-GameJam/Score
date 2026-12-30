import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LanguageService } from './language';
import { lazyPage } from './lazy-page';
import { NotFound } from './public/status';

describe('lazy page recovery', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    sessionStorage.removeItem('score-bundle-retry');
  });

  async function missingBundle(message: string) {
    const component = await lazyPage<never>(Promise.reject(new TypeError(message)));
    const reload = vi.spyOn(component.prototype, 'reload').mockImplementation(() => {});
    TestBed.inject(LanguageService).set('en');
    return { component, reload };
  }

  it('reloads a missing chunk once, then offers a retry until the next successful import', async () => {
    const { component, reload } = await missingBundle(
      'Failed to fetch dynamically imported module: /chunk-OLD.js',
    );
    const first = TestBed.createComponent(component);
    first.detectChanges();
    expect(reload).toHaveBeenCalledOnce();
    first.destroy();
    const second = TestBed.createComponent(component);
    second.detectChanges();
    expect(reload).toHaveBeenCalledOnce();
    expect(second.nativeElement.querySelector('[role=alert]').textContent).toContain(
      'Couldn’t load',
    );
    second.nativeElement.querySelector('button').click();
    expect(reload).toHaveBeenCalledTimes(2);
    expect(await lazyPage(Promise.resolve(NotFound))).toBe(NotFound);
    expect(sessionStorage.getItem('score-bundle-retry')).toBeNull();
  });

  it('requires a manual retry if storage is blocked', async () => {
    const { component, reload } = await missingBundle('Importing a module script failed.');
    TestBed.inject(LanguageService).set('de');
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Storage blocked', 'SecurityError');
    });
    const page = TestBed.createComponent(component);
    page.detectChanges();
    expect(reload).not.toHaveBeenCalled();
    expect(page.nativeElement.querySelector('button').textContent).toContain('Erneut versuchen');
  });

  it('does not reload an offline page or mask application errors', async () => {
    const { component, reload } = await missingBundle('error loading dynamically imported module');
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    TestBed.createComponent(component).detectChanges();
    expect(reload).not.toHaveBeenCalled();
    const error = new TypeError('An unrelated application error');
    await expect(lazyPage(Promise.reject(error))).rejects.toBe(error);
  });
});
