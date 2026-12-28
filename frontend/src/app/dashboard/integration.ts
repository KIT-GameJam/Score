import { Location } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { clients, InlineCode, setupCopy, usesLocalApi } from '../client-setup';
import { LanguageService } from '../language';
import { OwnerGame } from '../models';

const platforms = [
  { id: 'godot', label: 'Godot', icon: 'godotengine', target: 'godot-gdscript' },
  { id: 'unity', label: 'Unity', icon: 'unity', target: 'unity-csharp' },
  { id: 'unreal', label: 'Unreal', icon: 'unrealengine', target: 'unreal-cpp' },
  { id: 'python', label: 'Python', icon: 'python', target: 'python' },
] as const;

@Component({
  selector: 'app-integration',
  imports: [RouterLink, InlineCode],
  templateUrl: './integration.html',
  styleUrl: './integration.scss',
})
export class Integration {
  readonly game = input.required<OwnerGame>();
  readonly apiBase = input<string>();
  protected readonly local = computed(() => usesLocalApi(this.apiBase()));
  private readonly i18n = inject(LanguageService);
  protected readonly t = this.i18n.t;
  protected readonly copy = computed(() => setupCopy[this.i18n.language()]);
  protected readonly platforms = platforms;
  protected readonly clients = clients;
  private readonly fromDocs = (inject(Location).getState() as { client?: unknown } | null)?.client;
  protected readonly platform = signal(
    platforms.find((entry) => entry.target === this.fromDocs) ?? platforms[0],
  );
  protected readonly godot = signal<'godot-gdscript' | 'godot-csharp'>(
    this.fromDocs === 'godot-csharp' ? 'godot-csharp' : 'godot-gdscript',
  );
  protected readonly target = computed(() =>
    this.platform().id === 'godot' ? this.godot() : this.platform().target,
  );
  protected readonly client = computed(() => clients[this.target()]);
}
