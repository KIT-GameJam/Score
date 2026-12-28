import type { Client } from '../client-setup';
import type { Unit } from '../models';
import { endpoints } from './content';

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

type Endpoint = (typeof endpoints)[number];

const unrealOutput = {
  player: 'TEXT("%d"), Result.bPlayedThisGame ? 1 : 0',
  confirm: 'TEXT("%s"), *Result.Name',
  progress: 'TEXT("%d"), Result.Progress',
  highscore: 'TEXT("%lld"), static_cast<long long>(Result.Highscore)',
  achievement: 'TEXT("%d"), Result.bUnlocked ? 1 : 0',
  achievements: 'TEXT("%d"), Result.Achievements.Num()',
  leaderboard: 'TEXT("%d"), Result.Entries.Num()',
} as const;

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
  'unreal-cpp': clientCall(
    'unreal-cpp',
    endpoints.find((op) => op.id === 'progress')!,
  ),
  python: `import asyncio
import score

async def main():
    result = await score.progress(
        "Alex", 75
    )
    print(result["progress"])

try:
    asyncio.run(main())
except score.ScoreError as error:
    print(error.code)`,
};

export function curl(endpoint: Endpoint, origin: string): string {
  const request = ['curl -sS', '-H @-'];
  if (endpoint.method === 'POST') {
    request.push("-H 'Content-Type: application/json'", `-d '${JSON.stringify(endpoint.input)}'`);
  }
  const query = endpoint.method === 'GET' ? endpoint.input : '';
  request.push(`'${origin}${endpoint.path}${query}'`, '<<< "X-API-Key: $SCORE_API_KEY"');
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
  const pascal = method[0]!.toUpperCase() + method.slice(1);
  const read = endpoint.method === 'GET';
  switch (target) {
    case 'godot-gdscript':
      return `${read ? 'var result := ' : ''}await Score.${method}(${args.join(', ')})`;
    case 'godot-csharp':
      return `${read ? 'var result = ' : ''}await Score.${pascal}(${args.join(', ')});`;
    case 'unity-csharp':
      return `StartCoroutine(Score.${pascal}(${[...args, 'result =>'].join(', ')}
{
    if (result.ok) Debug.Log(result.${unityFields[endpoint.id]});
    else Debug.LogWarning(result.error.code);
}));`;
    case 'unreal-cpp': {
      const inputs = args.map((arg) => (arg.startsWith('"') ? `TEXT(${arg})` : arg));
      const callback = '[](const FJamScore::FResult& Result)';
      return `FJamScore::${pascal}(${[...inputs, callback].join(', ')}
{
    if (Result.IsOk())
    {
        UE_LOG(LogTemp, Display, ${unrealOutput[endpoint.id]});
    }
    else
    {
        UE_LOG(LogTemp, Warning, TEXT("%s"), *Result.ErrorCode);
    }
});`;
    }
    case 'python':
      return `${read ? 'result = ' : ''}await score.${method}(${args.join(', ')})`;
  }
}
