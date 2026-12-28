import { Component, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LanguageService } from '../language';
import { OwnerGame } from '../models';

const platforms = [
  { id: 'godot', label: 'Godot', icon: 'godotengine' },
  { id: 'unity', label: 'Unity', icon: 'unity' },
  { id: 'python', label: 'Python', icon: 'python' },
] as const;
const files = {
  'godot-gdscript': 'Score.gd',
  'godot-csharp': 'Score.cs',
  'unity-csharp': 'Score.cs',
  python: 'score.py',
} as const;

@Component({
  selector: 'app-integration',
  imports: [RouterLink],
  templateUrl: './integration.html',
  styleUrl: './integration.scss',
})
export class Integration {
  readonly game = input.required<OwnerGame>();
  protected readonly t = inject(LanguageService).t;
  protected readonly platforms = platforms;
  protected readonly engine = signal<(typeof platforms)[number]['id']>('godot');
  protected readonly godot = signal<'godot-gdscript' | 'godot-csharp'>('godot-gdscript');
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
  protected readonly filename = computed(() => files[this.target()]);
}
