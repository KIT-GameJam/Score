# Score website

The Angular application serves the public standings and the owner dashboard.
It uses one same-origin website API. Only generated game clients communicate
directly with the separate game API.

## Local development

Start Django on port 8000 using the [project setup](../README.md). In this
directory use Node.js 26.x and the pnpm version pinned in
[package.json](package.json). Node.js 24.x from 24.15 onward also works.
Run these commands in a second terminal.

```sh
pnpm install --frozen-lockfile
pnpm start
```

Open [localhost:4200](http://localhost:4200). The Angular development server
forwards `/api/`, `/admin/`, `/auth/` and `/static/` requests to Django and keeps
the original host for session and CSRF checks. To try the dashboard locally
without itch.io, sign in with a development administrator account at
[/admin/](http://localhost:4200/admin/) and visit
[/dashboard](http://localhost:4200/dashboard). No example players or games
are added by the frontend.

The language switch changes the current page in place and stores only the
chosen language. Developer text and arcade names remain unchanged. Visible
public pages refresh every three seconds. A temporary outage leaves the last
successful result on screen until the next successful refresh. A removed page
clears its results.

## Checks

Angular 22 requires TypeScript 6.0.x. When upgrading Angular, check its
[compatibility table](https://angular.dev/reference/versions) and update
the TypeScript range and [Dependabot rule](../.github/dependabot.yml)
together.

```sh
pnpm typecheck
pnpm test
pnpm build
```

The Vitest suite uses Angular's HTTP test backend. It exercises polling and
recovery, player links and jam changes, localized score displays, owner
actions, CSRF headers, session expiry and the one-time key dialog. Use
`pnpm format` to format the source.

The production build writes static files to `dist/score/browser/` and
dependency notices to `dist/score/3rdpartylicenses.txt`. The
[frontend image](Dockerfile) packages both for Caddy. Browser assets,
including the Space Grotesk font, are served locally.
