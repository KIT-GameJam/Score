import { Location } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ClientSetup, clients } from '../client-setup';
import { LanguageService } from '../language';
import { OwnerGame } from '../models';

const platforms = [
  { id: 'godot', label: 'Godot', icon: 'godotengine' },
  { id: 'unity', label: 'Unity', icon: 'unity' },
  { id: 'python', label: 'Python', icon: 'python' },
] as const;

@Component({
  selector: 'app-integration',
  imports: [RouterLink, ClientSetup],
  templateUrl: './integration.html',
  styleUrl: './integration.scss',
})
export class Integration {
  readonly game = input.required<OwnerGame>();
  readonly apiBase = input<string>();
  protected readonly t = inject(LanguageService).t;
  protected readonly platforms = platforms;
  private readonly fromDocs = (inject(Location).getState() as { client?: unknown } | null)?.client;
  protected readonly engine = signal<(typeof platforms)[number]['id']>(
    this.fromDocs === 'unity-csharp' ? 'unity' : this.fromDocs === 'python' ? 'python' : 'godot',
  );
  protected readonly godot = signal<'godot-gdscript' | 'godot-csharp'>(
    this.fromDocs === 'godot-csharp' ? 'godot-csharp' : 'godot-gdscript',
  );
  protected readonly target = computed(() => {
    switch (this.engine()) {
      case 'godot':
        return this.godot();
      case 'unity':
        return 'unity-csharp';
      case 'python':
        return 'python';
    }
  });
  protected readonly filename = computed(() => clients[this.target()].file);
}
