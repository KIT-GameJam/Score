import { JsonPipe } from '@angular/common';
import { httpResource } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { Session, Unit, units } from '../models';
import { pageTitle } from '../public/feed';
import { copy, endpoints, errors } from './content';

@Component({
  selector: 'app-api-reference',
  imports: [JsonPipe, RouterLink],
  templateUrl: './api-reference.html',
  styleUrl: './api-reference.scss',
})
export class ApiReference {
  private readonly jamId = inject(Router).currentNavigation()?.extras.state?.['jamId'];
  protected readonly dashboardUrl =
    Number.isSafeInteger(this.jamId) && this.jamId > 0
      ? '/dashboard/jams/' + this.jamId
      : '/dashboard';
  protected readonly i18n = inject(LanguageService);
  protected readonly text = computed(() => copy[this.i18n.language()]);
  protected readonly endpoints = endpoints;
  protected readonly units = Object.keys(units) as Unit[];
  protected readonly defaults = units;
  protected readonly errors = errors;
  protected readonly errorExample = {
    error: { code: 'invalid_key', message: 'A valid game key is required.' },
  };
  protected readonly base = httpResource(() => ({ url: '/api/session', timeout: 8000 }), {
    parse: (raw) => (raw as Session).api_base_url,
  });
  protected readonly origin = computed(() =>
    this.base.hasValue() ? this.base.value()?.replace(/\/v1$/, '') : '',
  );

  constructor() {
    pageTitle(() => this.text().title);
  }
}
