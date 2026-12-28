import { JsonPipe } from '@angular/common';
import { httpResource } from '@angular/common/http';
import { Component, computed, inject, linkedSignal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Client, ClientSetup, clients, InlineCode } from '../client-setup';
import { LanguageService } from '../language';
import { Session, Unit, units } from '../models';
import { pageTitle } from '../public/feed';
import { copy, endpoints, errorFields, errorsFor } from './content';
import { clientCall, curl, samples, values } from './examples';

@Component({
  selector: 'app-api-reference',
  imports: [JsonPipe, RouterLink, ClientSetup, InlineCode],
  templateUrl: './api-reference.html',
  styleUrl: './api-reference.scss',
})
export class ApiReference {
  protected readonly jamId = inject(Router).currentNavigation()?.extras.state?.['jamId'];
  protected readonly dashboardUrl =
    Number.isSafeInteger(this.jamId) && this.jamId > 0
      ? '/dashboard/jams/' + this.jamId
      : '/dashboard';
  protected readonly i18n = inject(LanguageService);
  protected readonly text = computed(() => copy[this.i18n.language()]);
  protected readonly endpoints = endpoints;
  protected readonly units = Object.keys(units) as Unit[];
  protected readonly defaults = units;
  protected readonly values = values;
  protected readonly errorFields = errorFields;
  protected readonly errors = computed(() => errorsFor(this.target()));
  protected readonly errorExample = {
    error: { code: 'invalid_key', message: 'A valid game key is required.' },
  };
  protected readonly base = httpResource(() => ({ url: '/api/session', timeout: 8000 }), {
    parse: (raw) => (raw as Session).api_base_url,
  });
  protected readonly origin = computed(() =>
    this.base.hasValue() ? this.base.value()?.replace(/\/v1$/, '') : '',
  );

  private readonly params = toSignal(inject(ActivatedRoute).queryParamMap, { requireSync: true });
  protected readonly targets = Object.keys(clients) as Client[];
  protected readonly clients = clients;
  protected readonly target = computed(() =>
    this.targets.find((id) => id === this.params().get('client')),
  );
  protected readonly clientCall = clientCall;
  protected readonly curl = curl;
  protected readonly sample = computed(() => {
    const target = this.target();
    if (target) return samples[target];
    const progress = endpoints.find((op) => op.id === 'progress')!;
    return this.origin() ? curl(progress, this.origin()) : '';
  });
  protected readonly clipboard = linkedSignal({
    source: this.sample,
    computation: (): 'idle' | 'copied' | 'manual' => 'idle',
  });

  constructor() {
    pageTitle(() => this.text().title);
  }

  protected async copyCode(code: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(code);
      if (code === this.sample()) this.clipboard.set('copied');
    } catch {
      if (code === this.sample()) this.clipboard.set('manual');
    }
  }
}
