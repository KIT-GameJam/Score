import { Component, computed, inject, input, linkedSignal } from '@angular/core';
import { LanguageService } from '../language';
import { copy } from './content';

// A few token types cover the fixed examples. Keep whitespace and punctuation
// as text so selecting the code is equivalent to using the copy button.
const tokens =
  /"[^"\n]*"|'[^'\n]*'|\b(?:async|await|extends|class|public|private|override|partial|func|def|try|except|catch|as|import|using|return|var|void|if|else|true|false|null|const|static_cast|long)\b|\b\d+\b/g;

function highlight(code: string) {
  const parts: { text: string; kind: string }[] = [];
  let pos = 0;
  for (const match of code.matchAll(tokens)) {
    const text = match[0];
    if (pos < match.index) parts.push({ text: code.slice(pos, match.index), kind: '' });
    const kind = /^['"]/.test(text) ? 'string' : /^\d/.test(text) ? 'number' : 'keyword';
    parts.push({ text, kind });
    pos = match.index + text.length;
  }
  if (pos < code.length) parts.push({ text: code.slice(pos), kind: '' });
  return parts;
}

@Component({
  selector: 'app-code-sample',
  template: `
    @let source = !!label() || inlineCopy();
    @if (source) {
      <div class="row split" [class.compact]="inlineCopy()">
        @if (label(); as label) {
          <strong>{{ label }}</strong>
        }
        <button type="button" class="text-action" (click)="copyCode()" aria-live="polite">
          {{ clipboard() === 'copied' ? t().copied : t().copy }}
        </button>
      </div>
    }
    <pre
      [class.source-code]="source"
      [attr.tabindex]="source ? 0 : null"
      [attr.role]="source ? 'region' : null"
      [attr.aria-label]="source ? label() || t().language : null"
    ><code>@for (part of parts(); track $index) {<span [class]="part.kind">{{ part.text }}</span>}</code></pre>
    @if (clipboard() === 'manual') {
      <small role="status">{{ t().manual }}</small>
    }
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
      background: var(--code-bg);
      border-radius: 4px;
    }
    .row {
      padding: 0.45rem 1rem;
      border-bottom: 1px solid var(--rule);
      font-size: 0.875rem;
      gap: 0.25rem 0.75rem;
    }
    button {
      font-size: inherit;
    }
    .compact {
      float: right;
      padding: 0.78rem 1rem 0.45rem;
      border: none;
    }
    pre {
      margin: 0;
      padding: 1rem;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      line-height: 1.53;
    }
    .source-code {
      white-space: pre;
      overflow-x: auto;
      overscroll-behavior-x: contain;
      scrollbar-width: thin;
    }
    code {
      font-size: 0.875rem;
      font-family: Consolas, 'Liberation Mono', monospace;
    }
    .keyword {
      color: var(--keyword);
      font-weight: 600;
    }
    .string {
      color: var(--string);
    }
    .number {
      color: var(--number);
    }
    small {
      display: block;
      padding: 0 1rem 0.75rem;
    }
    @media (max-width: 42rem) {
      .compact {
        float: none;
        justify-content: flex-end;
        padding-block: 0.25rem 0;
      }
      .compact + pre {
        padding-top: 0.25rem;
      }
    }
    @media (max-width: 30rem) {
      .row,
      pre {
        padding-inline: 0.5rem;
      }
      code {
        font-size: 0.8125rem;
      }
    }
  `,
})
export class CodeSample {
  readonly code = input.required<string>();
  readonly label = input<string>();
  readonly inlineCopy = input(false);
  private readonly i18n = inject(LanguageService);
  protected readonly t = computed(() => copy[this.i18n.language()]);
  protected readonly parts = computed(() => highlight(this.code()));
  protected readonly clipboard = linkedSignal({
    source: this.code,
    computation: (): 'idle' | 'copied' | 'manual' => 'idle',
  });

  protected async copyCode(): Promise<void> {
    const code = this.code();
    try {
      await navigator.clipboard.writeText(code);
      if (code === this.code()) this.clipboard.set('copied');
    } catch {
      if (code === this.code()) this.clipboard.set('manual');
    }
  }
}
