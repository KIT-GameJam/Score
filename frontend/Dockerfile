FROM node:26-slim AS source
WORKDIR /web
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN npm install -g "$(node -p 'require("./package.json").packageManager')" \
    && pnpm install --frozen-lockfile
COPY angular.json tsconfig*.json ./
COPY public/ public/
COPY src/ src/

FROM source AS checks
ENV CI=true
RUN pnpm typecheck && pnpm test

FROM source AS build
RUN pnpm build

FROM caddy:2-alpine
COPY --from=build /web/dist/score/browser/ /srv/site/
COPY --from=build /web/dist/score/3rdpartylicenses.txt /srv/site/3rdpartylicenses.txt
