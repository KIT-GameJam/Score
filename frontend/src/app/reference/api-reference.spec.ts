import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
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
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([{ path: 'docs/api', component: ApiReference }]),
      ],
    });
    http = TestBed.inject(HttpTestingController);
    language = TestBed.inject(LanguageService);
    language.set('en');
    fixture = TestBed.createComponent(ApiReference);
    page = fixture.nativeElement;
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    http.verify();
  });

  async function loadSession(apiBase = url): Promise<void> {
    http.expectOne({ method: 'GET', url: '/api/session' }).flush({
      user: { name: 'PrivateAccount', staff: true },
      login_available: true,
      api_base_url: apiBase,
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
    expect([...page.querySelectorAll('#units th code')].map((el) => el.textContent)).toEqual(
      Object.keys(units),
    );
    expect(page.querySelector('#units')?.textContent).toContain('01:23.456');
    expect(page.querySelector('#units')?.textContent).toContain('75.00%');
    const errors = page.querySelector('#errors')!.textContent;
    for (const term of ['600', '4 KiB', '401 invalid_key', '429 rate_limited', 'Retry-After']) {
      expect(errors).toContain(term);
    }
  });

  it('builds a complete cURL command for each endpoint from the configured host', async () => {
    await loadSession();
    const example = page.querySelector('.source pre')!.textContent!;
    expect(example).toContain('curl -sS ' + '\\' + '\n  -H');
    expect(example).toContain(`-d '{"name":"Alex","progress":75}'`);
    expect(example).toContain(`'${url}/progress'`);
    for (const op of page.querySelectorAll('.endpoints details')) {
      const request = op.querySelector('.request-url')!.textContent!.trim();
      const command = op.querySelector('.call')!.textContent!;
      expect(command).toContain(request.split(' ')[1]);
      expect(command).toContain('X-API-Key: $SCORE_API_KEY');
      expect(command.includes('Content-Type: application/json')).toBe(request.startsWith('POST'));
    }
    expect(page.querySelector('.rules')!.textContent).toContain('ALEX share results.');
  });

  it('uses the requested client and switches examples without losing the open endpoint', async () => {
    await loadSession();
    const router = TestBed.inject(Router);
    const detail = page.querySelector<HTMLDetailsElement>('#achievement')!;
    detail.open = true;
    for (const [client, sample, prefix, delay] of [
      [
        'godot-gdscript',
        'await Score.progress("Alex", 75)',
        'await Score.',
        'result.error.retry_after',
      ],
      ['godot-csharp', 'await Score.Progress("Alex", 75)', 'await Score.', 'error.RetryAfter'],
      [
        'unity-csharp',
        'StartCoroutine(Score.Progress("Alex", 75',
        'StartCoroutine(Score.',
        'result.retryAfter',
      ],
      ['python', 'await score.progress("Alex", 75)', 'await score.', 'error.retry_after'],
      ['unknown', 'curl -sS', '', 'Retry-After'],
    ] as const) {
      await router.navigateByUrl('/docs/api?client=' + client);
      await fixture.whenStable();
      expect(page.querySelector('.source pre')!.textContent).toContain(sample);
      if (prefix) {
        const csharp = client.endsWith('csharp');
        const calls = [...page.querySelectorAll('.call')].map((el) => el.textContent);
        const methods = [
          'player',
          'confirm',
          'progress',
          'highscore',
          'unlock',
          'achievements',
          'leaderboard',
        ];
        expect(calls).toHaveLength(methods.length);
        methods.forEach((name, i) => {
          const method = csharp ? name[0]!.toUpperCase() + name.slice(1) : name;
          expect(calls[i]).toContain(prefix + method + '(');
        });
        expect(calls[3]).toContain('"Alex", 83456');
        expect(calls[4]).toContain('"Alex", "first_win"');
        expect(calls[5]).toContain(client === 'unity-csharp' ? 'Achievements(result =>' : '()');
        expect(page.querySelector('#errors')!.textContent).toContain('already retried');
      }
      expect(page.querySelector('#errors')!.textContent).toContain(delay);
      expect(page.textContent).not.toContain('localhost');
      expect(detail.querySelector('.call')!.textContent).toContain('first_win');
      expect(detail.open).toBe(true);
      expect(page.querySelectorAll('nav a[aria-current]')).toHaveLength(1);
    }
  });

  it('warns about localhost downloads and describes key precedence in both languages', async () => {
    await loadSession('http://api.localhost:8000/v1');
    await TestBed.inject(Router).navigateByUrl('/docs/api?client=godot-gdscript');
    await fixture.whenStable();
    const setup = page.querySelector('app-client-setup')!;
    expect(setup.textContent).toContain('localhost');
    expect(setup.textContent).toContain('SCORE_API_KEY overrides');
    expect(setup.textContent).toContain('named Score.');
    language.set('de');
    fixture.detectChanges();
    expect(setup.textContent).toContain('SCORE_API_KEY Vorrang');
    expect(setup.textContent).toContain('localhost');
    expect(page.querySelector('#errors')!.textContent).toContain('result.error.retry_after');
  });

  it('copies just the displayed code and handles unavailable clipboard access', async () => {
    await loadSession();
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error());
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    const button = page.querySelector<HTMLButtonElement>('.source button')!;
    button.click();
    await fixture.whenStable();
    expect(writeText).toHaveBeenCalledWith(page.querySelector('.source pre')!.textContent);
    expect(button.textContent).toContain('Copied');
    button.click();
    await fixture.whenStable();
    expect(page.querySelector('.start [role=status]')!.textContent).toContain('manually');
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
    expect(page.querySelector('.page-header button')).toBeNull();
    expect(page.querySelector('.source pre')?.textContent).toContain(url);
  });
});
