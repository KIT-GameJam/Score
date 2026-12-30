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
the [jam directory](http://localhost:4200/). Open a jam and select
**Register a game**. The [dashboard](http://localhost:4200/dashboard)
opens existing games. The [game API reference](http://localhost:4200/docs/api)
is available without signing in. The frontend adds no example players or games.

The site follows the device's light or dark setting until you select a mode
in the top right. The browser remembers the mode and language locally.
Switching languages preserves developer text and arcade names.

Visible public pages load immediately. The first refresh waits three to
four and a half seconds to spread requests across tabs. Later refreshes
run every three seconds. During an outage, pages keep the last successful
result on screen. A removed page clears its results.
Jam and game leaderboards use 100 rows per page. The `page` and `q` query
parameters select the page and filter names across the whole board.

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
including the Space Grotesk font, are served locally. The build disables
critical CSS inlining because Angular only extracts the light palette from
the empty app shell. Loading both palettes before the first paint prevents
a white flash in night mode.

An open tab may still reference an old JavaScript file after a deployment.
If the dashboard or API guide fails to load that file, the browser reloads
the requested URL once. A second failure shows a retry button. Offline
visitors and browsers without session storage get the button immediately.

The [Godot](https://github.com/simple-icons/simple-icons/blob/develop/icons/godotengine.svg),
[Unity](https://github.com/simple-icons/simple-icons/blob/develop/icons/unity.svg),
[Unreal Engine](https://github.com/simple-icons/simple-icons/blob/develop/icons/unrealengine.svg)
and [Python](https://github.com/simple-icons/simple-icons/blob/develop/icons/python.svg)
SVGs in `public/icons` use paths from
[Simple Icons](https://github.com/simple-icons/simple-icons/blob/develop/LICENSE.md)
with local fill colors. They make no requests to a third-party CDN.
