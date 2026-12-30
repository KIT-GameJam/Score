import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LanguageService } from '../language';
import { units } from '../models';
import { ApiReference } from './api-reference';
import { samples } from './examples';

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

  async function visit(href: string) {
    await TestBed.inject(Router).navigateByUrl(href);
    await fixture.whenStable();
  }

  async function topic(id: string) {
    const link = page.querySelector<HTMLAnchorElement>(`#api-topics a[href$="#${id}"]`)!;
    await visit(link.getAttribute('href')!);
    expect(link.getAttribute('aria-current')).toBe('page');
    expect(page.querySelectorAll('#api-topics [aria-current]')).toHaveLength(1);
  }

  it('shows the deployment URL and header rules without account details or a key form', async () => {
    await loadSession();
    expect(page.querySelector('#api-base')?.textContent).toBe(url);
    expect(page.querySelector('.back')?.getAttribute('href')).toBe('/dashboard');
    expect(page.textContent).not.toContain('PrivateAccount');
    expect(page.querySelector('input, form')).toBeNull();
    await topic('requests');
    expect(page.textContent).toContain('X-API-Key');
    expect(page.textContent).toContain('Content-Type: application/json');
    expect(page.querySelector('.rules')!.textContent).toContain('ALEX share results.');
  });

  it('opens one topic at a time and shows a complete cURL example per operation', async () => {
    await loadSession();
    const example = page.querySelector('.source pre')!.textContent!;
    expect(example).toContain('curl -sS ' + '\\' + '\n  -H');
    expect(example).toContain(`-d '{"name":"Alex","progress":75}'`);
    expect(example).toContain(`'${url}/progress'`);
    const operations = [
      ['player', 'GET', 'player?name=Alex'],
      ['confirm', 'POST', 'player/confirm'],
      ['progress', 'POST', 'progress'],
      ['highscore', 'POST', 'highscore'],
      ['achievement', 'POST', 'achievement'],
      ['achievements', 'GET', 'achievements'],
      ['leaderboard', 'GET', 'leaderboard?limit=25&offset=0'],
    ] as const;
    for (const [id, method, path] of operations) {
      await topic(id);
      expect(page.querySelectorAll('.endpoint')).toHaveLength(1);
      expect(page.querySelector('.source')).toBeNull();
      const request = page.querySelector('.request-url')!.textContent!.trim();
      expect(request).toBe(`${method} ${url}/${path}`);
      expect(page.querySelector('.request-url span')!.textContent).toBe(`${url}/${path}`);
      const command = page.querySelector('.call pre')!.textContent!;
      expect(command).toContain(`'${url}/${path}'`);
      expect(command).toContain('-H @-');
      expect(command).toContain('<<< "X-API-Key: $SCORE_API_KEY"');
      expect(command.includes('Content-Type: application/json')).toBe(method === 'POST');
      const examples = [...page.querySelectorAll('.examples pre code')];
      expect(examples).toHaveLength(method === 'POST' ? 2 : 1);
      if (method === 'POST') {
        expect(JSON.parse(examples[0]!.textContent!)).toHaveProperty('name', 'Alex');
      }
      expect(JSON.parse(examples.at(-1)!.textContent!)).toBeTypeOf('object');
    }
  });

  it('keeps code whitespace intact, including after switching topics and clients', async () => {
    await loadSession();
    for (const [client, sample] of Object.entries(samples)) {
      await visit('/docs/api?client=' + client);
      expect(page.querySelector('.source pre')!.textContent).toBe(sample);
      expect(page.querySelector('.source .keyword')).not.toBeNull();
      const unreal = client === 'unreal-cpp';
      const prefix = {
        'godot-gdscript': 'await Score.',
        'godot-csharp': 'await Score.',
        'unity-csharp': 'StartCoroutine(Score.',
        'unreal-cpp': 'FJamScore::',
        python: 'await score.',
      }[client];
      for (const id of [
        'player',
        'confirm',
        'progress',
        'highscore',
        'achievement',
        'achievements',
        'leaderboard',
      ]) {
        await topic(id);
        const name = id === 'achievement' ? 'unlock' : id;
        const method =
          unreal || client.endsWith('csharp') ? name[0]!.toUpperCase() + name.slice(1) : name;
        const call = page.querySelector('.call pre')!.textContent;
        expect(call).toContain(prefix + method + '(');
        if (['player', 'achievements', 'leaderboard'].includes(id) && prefix?.startsWith('await'))
          expect(call).toMatch(/result :?= await/);
        if (id === 'highscore')
          expect(call).toContain(unreal ? 'TEXT("Alex"), 83456' : '"Alex", 83456');
        if (id === 'achievement')
          expect(call).toContain(
            unreal ? 'TEXT("Alex"), TEXT("first_win")' : '"Alex", "first_win"',
          );
        if (id === 'achievements' && !unreal)
          expect(call).toContain(client === 'unity-csharp' ? 'Achievements(result =>' : '()');
        expect(page.querySelectorAll('.languages a[aria-current]')).toHaveLength(1);
        for (const link of page.querySelectorAll<HTMLAnchorElement>('.languages a')) {
          expect(link.hash).toBe('#' + id);
        }
      }
    }
  });

  it('explains the Unreal module, desktop packaging and callback results in both languages', async () => {
    await loadSession();
    await visit('/docs/api?client=unreal-cpp');
    expect(page.querySelector('.languages [aria-current]')?.textContent).toBe('Unreal C++');
    expect(page.querySelector('.source strong')?.textContent).toBe('BeginPlay()');
    const setup = page.querySelector('.start')!;
    expect(setup.textContent).toContain('desktop builds');
    expect(setup.textContent).toContain('doesn’t run in a browser');
    language.set('de');
    fixture.detectChanges();
    expect(setup.textContent).toContain('Kompiliere das Projekt neu');
    expect(setup.textContent).toContain('läuft nicht im Browser');
    for (const term of [
      '.Build.cs',
      '"HTTP"',
      '"Json"',
      'PrivateDependencyModuleNames',
      '#include "JamScore.h"',
      'Super::BeginPlay()',
      'Content/Score/score.key',
      'Additional Non-Asset Directories to Package',
      'SCORE_API_KEY',
    ])
      expect(setup.textContent).toContain(term);
    for (const [id, field] of [
      ['player', 'Result.bPlayedThisGame'],
      ['confirm', '*Result.Name'],
      ['progress', 'Result.Progress'],
      ['highscore', 'static_cast<long long>(Result.Highscore)'],
      ['achievement', 'Result.bUnlocked'],
      ['achievements', 'Result.Achievements.Num()'],
      ['leaderboard', 'Result.Entries.Num()'],
    ] as const) {
      await topic(id);
      const call = page.querySelector('.call pre')!.textContent;
      expect(call).toContain('[](const FJamScore::FResult& Result)');
      expect(call).toContain('if (Result.IsOk())');
      expect(call).toContain(field);
      expect(call).toContain('*Result.ErrorCode');
      if (id === 'leaderboard') expect(call).toContain('Leaderboard([]');
      if (id === 'progress') expect(call).toBe(samples['unreal-cpp']);
    }
    await topic('errors');
    expect(page.querySelector('#errors')?.textContent).toContain('Result.ErrorCode');
  });

  it('supports direct links to units and errors and keeps their values localized', async () => {
    await loadSession();
    await visit('/docs/api#units');
    expect([...page.querySelectorAll('#units th code')].map((el) => el.textContent)).toEqual(
      Object.keys(units),
    );
    expect(page.querySelector('#units')?.textContent).toContain('01:23.456');
    expect(page.querySelector('#units')?.textContent).toContain('75.00%');
    await topic('errors');
    for (const term of ['600', '4 KiB', '401 invalid_key', '429 rate_limited', 'Retry-After']) {
      expect(page.querySelector('#errors')!.textContent).toContain(term);
    }
    for (const [client, delay] of [
      ['godot-gdscript', 'result.error.retry_after'],
      ['godot-csharp', 'error.RetryAfter'],
      ['unity-csharp', 'result.retryAfter'],
      ['unreal-cpp', 'Result.RetryAfter'],
      ['python', 'error.retry_after'],
    ] as const) {
      await visit('/docs/api?client=' + client + '#errors');
      expect(page.querySelector('#errors')!.textContent).toContain(delay);
      expect(page.querySelector('#errors')!.textContent).toContain('already retried');
    }
  });

  it('explains the terminal demo, player cap and rate limit in both languages', async () => {
    await loadSession();
    await visit('/docs/api?client=python');
    expect(page.querySelector('.start ol')?.textContent).toContain('asyncio.run()');
    expect(page.querySelector('.start ol')?.textContent).toContain('10 seconds');
    language.set('de');
    fixture.detectChanges();
    expect(page.querySelector('.start ol')?.textContent).toContain('Spielschleife');
    await topic('errors');
    expect(page.querySelector('#errors')?.textContent).toContain('Schlüsselwechsel');
    expect(page.querySelector('#errors')?.textContent).toContain('1.000 Spieler');
    language.set('en');
    fixture.detectChanges();
    expect(page.querySelector('#errors')?.textContent).toContain('Replacing the key');
    expect(page.querySelector('#errors')?.textContent).toContain('403 player_limit');
    expect(page.querySelector('#errors')?.textContent).toContain('1,000 players');
  });

  it('uses the cURL setup for unknown links and warns on local downloads', async () => {
    await loadSession('http://api.localhost:8000/v1');
    await visit('/docs/api?client=unknown#unrelated');
    expect(page.querySelector('.source pre')!.textContent).toContain('curl -sS');
    await visit('/docs/api?client=godot-gdscript');
    expect(page.querySelector('.start')?.textContent).toContain('named Score.');
    const setup = page.querySelector('.start')!;
    expect(setup.textContent).toContain('localhost');
    expect(setup.textContent).toContain('SCORE_API_KEY');
    language.set('de');
    fixture.detectChanges();
    expect(setup.textContent).toContain('SCORE_API_KEY Vorrang');
    expect(setup.textContent).toContain('localhost');
  });

  it.each([
    ['https://api.localhost:8443/v1', true],
    ['https://127.0.0.1:8443/v1', true],
    ['https://api.localhost.example.org/v1', false],
    ['https://api.example.org/v1', false],
  ])('checks the API host for local downloads from %s', async (base, local) => {
    await loadSession(base);
    await visit('/docs/api?client=unreal-cpp');
    expect(page.querySelector('.start')?.textContent?.includes('uses localhost')).toBe(local);
  });

  it('copies just the displayed code and handles unavailable clipboard access', async () => {
    await loadSession();
    const writeText = vi
      .fn()
      .mockResolvedValueOnce(undefined)
      .mockResolvedValueOnce(undefined)
      .mockRejectedValueOnce(new Error());
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    const button = page.querySelector<HTMLButtonElement>('.source button')!;
    button.click();
    await fixture.whenStable();
    expect(writeText).toHaveBeenLastCalledWith(page.querySelector('.source pre')!.textContent);
    expect(button.textContent).toContain('Copied');
    await visit('/docs/api?client=godot-csharp');
    expect(button.textContent).toContain('Copy code');
    expect(page.querySelector('.builds')!.textContent).not.toContain('localhost');
    await topic('progress');
    const copy = page.querySelector<HTMLButtonElement>('.call button')!;
    copy.click();
    await fixture.whenStable();
    expect(writeText).toHaveBeenLastCalledWith(page.querySelector('.call pre')!.textContent);
    copy.click();
    await fixture.whenStable();
    expect(page.querySelector('.call [role=status]')!.textContent).toContain('manually');
  });

  it('translates a deep link without changing the selected example or API contract', async () => {
    await loadSession();
    await visit('/docs/api?client=python#highscore');
    const example = page.querySelector('#highscore pre')!.textContent;
    expect(document.title).toBe('Submit a high score · Game API · Score');
    language.set('de');
    fixture.detectChanges();
    expect(document.title).toBe('Rekord einreichen · Spiel-API · Score');
    expect(page.querySelector('#api-topics [aria-current]')?.textContent).toContain(
      'Rekord einreichen',
    );
    expect(page.querySelector('#highscore pre')?.textContent).toBe(example);
    await topic('units');
    expect(page.querySelector('#units')?.textContent).toContain('Überlebenszeit');
    await topic('errors');
    expect(page.querySelector('#errors')?.textContent).toContain('Prüfe den Spielschlüssel');
    expect(page.querySelector('#errors')?.textContent).toContain('error.retry_after');
  });

  it('keeps the reference available and retries the session after an error', async () => {
    http.expectOne('/api/session').flush({}, { status: 503, statusText: 'Unavailable' });
    await fixture.whenStable();
    expect(page.querySelector('[role=status]')?.textContent).toContain(
      'Couldn’t load the base URL',
    );
    expect(page.querySelector('#api-base')).toBeNull();
    await topic('progress');
    expect(page.querySelector('.request-url')?.textContent).toContain('POST /v1/progress');
    expect(page.querySelector('.call')).toBeNull();
    page.querySelector<HTMLButtonElement>('header [role=status] button')!.click();
    fixture.detectChanges();
    await loadSession();
    expect(page.querySelector('#api-base')?.textContent).toBe(url);
    expect(page.querySelector('header [role=status] button')).toBeNull();
    expect(page.querySelector('.call pre')?.textContent).toContain(url);
  });
});
