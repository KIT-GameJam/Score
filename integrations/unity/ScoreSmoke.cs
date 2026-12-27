// SPDX-License-Identifier: MIT-0
// Optional manual smoke test for Score.cs. Use only in a private test scene.
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public sealed class ScoreSmoke : MonoBehaviour
{
    const int Percent = 37;
    readonly Queue<string> results = new Queue<string>();
    string player;
    bool armed, busy;
    float retryAt;

    void Awake()
    {
        player = "SMOKE" + Guid.NewGuid().ToString("N").Substring(0, 12).ToUpperInvariant();
    }

    void OnGUI()
    {
        GUILayout.BeginArea(new Rect(12, 12, Screen.width - 24, Screen.height - 24));
        GUILayout.Label("Score | Unity integration check");
        armed = GUILayout.Toggle(armed, "Private test deployment and disposable development key");

        int wait = Mathf.CeilToInt(retryAt - Time.realtimeSinceStartup);
        bool enabledBefore = GUI.enabled;
        GUI.enabled = enabledBefore && armed && !busy && wait <= 0;
        if (GUILayout.Button("Look up test player")) StartCoroutine(Request(false));
        if (GUILayout.Button("Send or replay 37%")) StartCoroutine(Request(true));
        GUI.enabled = enabledBefore;

        if (busy) GUILayout.Label("Waiting for Score...");
        else if (wait > 0) GUILayout.Label($"Wait {wait}s before sending again.");
        foreach (string line in results) GUILayout.Label(line);
        GUILayout.EndArea();
    }

    IEnumerator Request(bool submit)
    {
        busy = true;
        try
        {
            Score.Reply reply = null;
            if (submit) yield return Score.Progress(player, Percent, result => reply = result);
            else yield return Score.Player(player, result => reply = result);
            if (results.Count == 7) results.Dequeue();
            results.Enqueue((submit ? "Progress | " : "Lookup | ") + Describe(reply, submit));
        }
        finally
        {
            busy = false;
        }
    }

    string Describe(Score.Reply reply, bool submit)
    {
        // Keep names, keys, response bodies and server-provided text off screen.
        if (reply == null) return "No callback received.";
        if (reply.status == 401 && reply.error?.code == "invalid_key")
            return "HTTP 401 invalid_key";
        if (reply.status == 429)
        {
            retryAt = Time.realtimeSinceStartup + (reply.retryAfter > 0 ? reply.retryAfter : 60);
            if (reply.error?.code != "rate_limited" || reply.retryAfter <= 0)
                return "HTTP 429 missing error code or Retry-After. Check CORS.";
            return $"HTTP 429 rate_limited, Retry-After {reply.retryAfter}s";
        }
        if (reply.error?.code == "network_error")
            return "Network error. Restore connectivity and retry manually.";
        if (reply.status == 0 && reply.error?.code == "invalid_key")
            return "Missing or malformed local key. No HTTP request sent.";
        if (!reply.ok) return $"Unexpected response (status {reply.status}).";
        if (submit && reply.progress == Percent)
            return reply.updated ? "HTTP 200 progress saved" : "HTTP 200 replay unchanged";
        if (!submit && reply.name == player)
        {
            if (!reply.played_this_game && reply.progress == null && reply.highscore == null)
                return reply.exists_in_jam ? "HTTP 200 known elsewhere in jam" : "HTTP 200 unused name";
            if (reply.exists_in_jam && reply.played_this_game && reply.progress == Percent)
                return "HTTP 200 progress verified";
        }
        return "HTTP 200 unexpected test result.";
    }
}
