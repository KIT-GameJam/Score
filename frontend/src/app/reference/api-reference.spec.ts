import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { LanguageService } from '../language';
import { units } from '../models';
import { ApiReference } from './api-reference';

describe('Game API reference', () => {
  let fixture: ComponentFixture<ApiReference>;
  let http: HttpTestingController;
  let language: LanguageService;
  let page: HTMLElement;
  const url = 'https://api.example.test/v1';

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    http = TestBed.inject(HttpTestingController);
    language = TestBed.inject(LanguageService);
    language.set('en');
    fixture = TestBed.createComponent(ApiReference);
    page = fixture.nativeElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  async function loadSession(): Promise<void> {
    http.expectOne({ method: 'GET', url: '/api/session' }).flush({
      user: { name: 'PrivateAccount', staff: true },
      login_available: true,
      api_base_url: url,
    });
    await fixture.whenStable();
  }

  it('displays the configured base URL without account data or interactive credentials', async () => {
    await loadSession();
    expect(page.querySelector('#api-base')?.textContent).toBe(url);
    expect(page.querySelector('.back')?.getAttribute('href')).toBe('/dashboard');
    expect(page.textContent).not.toContain('PrivateAccount');
    expect(page.querySelector('input, form')).toBeNull();
    expect(page.textContent).toContain('X-API-Key');
    expect(page.textContent).toContain('Content-Type: application/json');
  });

  it('shows all seven operations with usable request and response examples', async () => {
    await loadSession();
    const operations = [...page.querySelectorAll('.endpoints details')];
    expect(operations.map((op) => op.querySelector('summary code')?.textContent)).toEqual([
      'GET /v1/player',
      'POST /v1/player/confirm',
      'POST /v1/progress',
      'POST /v1/highscore',
      'POST /v1/achievement',
      'GET /v1/achievements',
      'GET /v1/leaderboard',
    ]);
    for (const op of operations) {
      const request = op.querySelector('.request-url')!.textContent!;
      const examples = [...op.querySelectorAll('pre code')];
      const method = op.querySelector('summary code')!.textContent!;
      expect(request).toContain(method.replace('/v1', url));
      if (method.startsWith('POST')) {
        expect(JSON.parse(examples[0]!.textContent!)).toHaveProperty('name', 'Alex');
      }
      expect(JSON.parse(examples.at(-1)!.textContent!)).toBeTypeOf('object');
    }
    expect(page.querySelector('#leaderboard .request-url')?.textContent).toContain(
      '?limit=25&offset=0',
    );
    expect([...page.querySelectorAll('#units code')].map((el) => el.textContent)).toEqual(
      Object.keys(units),
    );
    const errors = page.querySelector('#errors')!.textContent;
    for (const term of ['600', '4 KiB', '401 invalid_key', '429 rate_limited', 'Retry-After']) {
      expect(errors).toContain(term);
    }
  });

  it('translates the open operation and title while keeping the API contract unchanged', async () => {
    await loadSession();
    const detail = page.querySelector<HTMLDetailsElement>('#highscore')!;
    detail.querySelector('summary')!.click();
    const example = detail.querySelector('pre')!.textContent;
    expect(detail.open).toBe(true);
    expect(document.title).toBe('Game API · Score');
    language.set('de');
    fixture.detectChanges();
    expect(document.title).toBe('Spiel-API · Score');
    expect(page.querySelector('#highscore[open] summary')?.textContent).toContain(
      'Rekord einreichen',
    );
    expect(page.querySelector('#highscore pre')?.textContent).toBe(example);
    expect(page.querySelector('#units')?.textContent).toContain('Überlebenszeit');
    expect(page.querySelector('#errors')?.textContent).toContain('Prüfe den Spielschlüssel');
  });

  it('keeps the reference available and retries the session after an error', async () => {
    http.expectOne('/api/session').flush({}, { status: 503, statusText: 'Unavailable' });
    await fixture.whenStable();
    expect(page.querySelector('[role=status]')?.textContent).toContain(
      'Couldn’t load the base URL',
    );
    expect(page.querySelector('#api-base')).toBeNull();
    expect(page.querySelectorAll('details')).toHaveLength(7);
    page.querySelector('button')!.click();
    fixture.detectChanges();
    await loadSession();
    expect(page.querySelector('#api-base')?.textContent).toBe(url);
    expect(page.querySelector('button')).toBeNull();
  });
});
