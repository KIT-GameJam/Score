import { JsonPipe } from '@angular/common';
import { httpResource } from '@angular/common/http';
import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Client, clients, InlineCode, setupCopy, usesLocalApi } from '../client-setup';
import { LanguageService } from '../language';
import { Session, Unit, units } from '../models';
import { pageTitle } from '../public/feed';
import { CodeSample } from './code-sample';
import { copy, endpoints, errorFields, errorsFor } from './content';
import { clientCall, curl, samples, values } from './examples';

@Component({
  selector: 'app-api-reference',
  imports: [JsonPipe, RouterLink, InlineCode, CodeSample],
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
  protected readonly instructions = computed(() => setupCopy[this.i18n.language()]);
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
  protected readonly local = computed(() => usesLocalApi(this.origin()));

  private readonly route = inject(ActivatedRoute);
  private readonly params = toSignal(this.route.queryParamMap, { requireSync: true });
  private readonly fragment = toSignal(this.route.fragment, { requireSync: true });
  protected readonly targets = Object.keys(clients) as Client[];
  protected readonly clients = clients;
  protected readonly target = computed(() =>
    this.targets.find((id) => id === this.params().get('client')),
  );
  protected readonly sections = computed(() => {
    const t = this.text();
    return [
      {
        title: '',
        topics: [
          { id: 'setup', label: t.setup },
          { id: 'requests', label: t.basics },
        ],
      },
      {
        title: t.endpoints,
        topics: endpoints.map((op) => ({ id: op.id, label: op[this.i18n.language()].label })),
      },
      {
        title: '',
        topics: [
          { id: 'units', label: t.units },
          { id: 'errors', label: t.errors },
        ],
      },
    ];
  });
  protected readonly topic = computed(
    () =>
      this.sections()
        .flatMap((group) => group.topics)
        .find((topic) => topic.id === this.fragment()) ?? this.sections()[0]!.topics[0]!,
  );
  protected readonly endpoint = computed(() => endpoints.find((op) => op.id === this.topic().id));
  protected readonly menuOpen = signal(false);
  private readonly article = viewChild.required<ElementRef<HTMLElement>>('article');
  private readonly focusTopic = signal<string | null>(null);

  protected readonly sample = computed(() => {
    const target = this.target();
    const op = this.endpoint();
    if (target) return op ? clientCall(target, op) : samples[target];
    const request = op ?? endpoints.find((endpoint) => endpoint.id === 'progress')!;
    return this.origin() ? curl(request, this.origin()) : '';
  });

  constructor() {
    pageTitle(() => this.topic().label + ' · ' + this.text().title);
    afterRenderEffect(() => {
      if (this.focusTopic() !== this.topic().id) return;
      this.focusTopic.set(null);
      this.article().nativeElement.focus({ preventScroll: true });
    });
  }

  protected selectTopic(event: MouseEvent, id: string) {
    if (event.ctrlKey || event.shiftKey || event.metaKey || event.altKey || event.button !== 0)
      return;
    this.menuOpen.set(false);
    this.focusTopic.set(id);
  }
}
