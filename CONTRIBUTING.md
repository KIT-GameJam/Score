# Contributing to Score

Start with the [feature specifications](docs/specs/README.md) and check
[open issues](https://github.com/KIT-GameJam/Score/issues) for related work.
Use the specification ID in the issue or pull request when one applies.

## Required bot attribution

These are contribution rules for this repository. The [MIT-0 license](LICENSE)
allows redistribution, including generated game clients, without attribution.

Bots and AI coding agents must disclose their involvement. If you publish
their work from your own account, keep the attribution intact.

- **Commits.** Every bot-authored or bot-assisted commit must include an
  `Assisted-by` trailer naming the tool. Place it after a blank line at the
  end of the commit message. Preserve it when amending, rebasing or squashing.
- **Issues and pull requests.** Every bot-authored issue and pull request
  must end with a separate visible line containing the robot emoji, the
  words “Authored by” and the bot's name. Include the marker even when
  GitHub displays a human account as the author.

For example, a commit made with OpenAI Codex looks like this.

```text
Show shared ranks on the jam leaderboard

Assisted-by: OpenAI Codex
```

An issue or pull request authored by Codex ends with this line.

```text
🤖 Authored by OpenAI Codex
```

Other bots must substitute their own names in both places. Human-only
contributions need no bot attribution.

## Making a change

1. Work on a branch and keep the change focused. Link the relevant issue
   and describe how to verify the result in your pull request.
2. Update the specs, examples and tests when behavior changes. During
   0.1.0, breaking changes are allowed and upgrade migrations are optional.
   Explain any need for a fresh development database or regenerated client.
3. Run the [local checks](README.md#checks-and-releases) and
   `python manage.py test`. For game integrations, include the engine and
   export target you tested.
4. Keep credentials out of examples, logs and screenshots. Use development
   keys for testing and keep production leaderboards free of test data.
5. Check the CI result and address failures before merging.
