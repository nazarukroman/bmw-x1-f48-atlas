FROM --platform=$BUILDPLATFORM oven/bun:1.4.5-alpine AS build
WORKDIR /app

COPY package.json pnpm-lock.yaml ./
RUN bun --bun add --global --trust "$(bun -p 'require("./package.json").packageManager')" \
    && pnpm install --frozen-lockfile

COPY index.html tsconfig.json RESEARCH.md ./
COPY public/ ./public/
COPY blender/review/*.jpg ./blender/review/
COPY blender/podium/review/front-reflections.jpg ./blender/podium/review/
COPY forma/wheel-comparison.jpg ./forma/
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY qa/model.test.ts ./qa/model.test.ts
RUN bun run test && bun run build

FROM nginx:stable-alpine
COPY deploy/nginx-gzip.conf /etc/nginx/conf.d/gzip.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
