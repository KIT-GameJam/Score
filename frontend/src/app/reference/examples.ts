import type { Client } from '../client-setup';
import type { Unit } from '../models';
import type { endpoints } from './content';

export const values: Record<Unit, number> = {
  points: 240,
  time_ms: 83456,
  survival_ms: 30400,
  distance_cm: 1250,
  shortest_cm: 405,
  percentage: 7500,
  count: 12,
  currency: 399,
};

export const samples: Record<Client, string> = {
  'godot-gdscript': `extends Node

func _ready() -> void:
    var result := await Score.progress("Alex", 75)
    if result.has("error"):
        push_warning(result.error.code)
        return
    print(int(result.progress))`,
  'godot-csharp': `using Godot;

public partial class ScoreTest : Node
{
    public override async void _Ready()
    {
        try
        {
            var result = await Score.Progress("Alex", 75);
            GD.Print(result.GetProperty("progress").GetInt32());
        }
        catch (Score.Failure error)
        {
            GD.PushWarning(error.Code);
        }
    }
}`,
  'unity-csharp': `using UnityEngine;

public class ScoreTest : MonoBehaviour
{
    void Start()
    {
        StartCoroutine(Score.Progress("Alex", 75, ShowProgress));
    }

    void ShowProgress(Score.Reply result)
    {
        if (result.ok) Debug.Log(result.progress);
        else Debug.LogWarning(result.error.code);
    }
}`,
  python: `import asyncio
import score

try:
    result = asyncio.run(
        score.progress("Alex", 75),
    )
    print(result["progress"])
except score.ScoreError as error:
    print(error.code)`,
};

type Endpoint = (typeof endpoints)[number];

export function curl(endpoint: Endpoint, origin: string): string {
  const request = ['curl -sS', '-H "X-API-Key: $SCORE_API_KEY"'];
  if (endpoint.method === 'POST') {
    request.push("-H 'Content-Type: application/json'", `-d '${JSON.stringify(endpoint.input)}'`);
  }
  const query = endpoint.method === 'GET' ? endpoint.input : '';
  request.push(`'${origin}${endpoint.path}${query}'`);
  return request.join(' \\\n  ');
}

const unityFields = {
  player: 'played_this_game',
  confirm: 'name',
  progress: 'progress',
  highscore: 'highscore',
  achievement: 'unlocked',
  achievements: 'achievements.Length',
  leaderboard: 'entries.Length',
} as const;

export function clientCall(target: Client, endpoint: Endpoint): string {
  const method = endpoint.id === 'achievement' ? 'unlock' : endpoint.id;
  const args =
    endpoint.method === 'POST'
      ? Object.values(endpoint.input).map((value) => JSON.stringify(value))
      : endpoint.id === 'player'
        ? ['"Alex"']
        : [];
  const csharp = method[0]!.toUpperCase() + method.slice(1);
  const read = endpoint.method === 'GET';
  switch (target) {
    case 'godot-gdscript':
      return `${read ? 'var result := ' : ''}await Score.${method}(${args.join(', ')})`;
    case 'godot-csharp':
      return `${read ? 'var result = ' : ''}await Score.${csharp}(${args.join(', ')});`;
    case 'unity-csharp':
      return `StartCoroutine(Score.${csharp}(${[...args, 'result =>'].join(', ')}
{
    if (result.ok) Debug.Log(result.${unityFields[endpoint.id]});
    else Debug.LogWarning(result.error.code);
}));`;
    case 'python':
      return `${read ? 'result = ' : ''}await score.${method}(${args.join(', ')})`;
  }
}
