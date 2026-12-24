FROM node:24.24.0-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS build
WORKDIR /app

ENV CI=true SKIP_INSTALL_SIMPLE_GIT_HOOKS=1
RUN npm install --global --no-audit --no-fund pnpm@9.3.0
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/config ./config
COPY frontend/public ./public
COPY frontend/src ./src

ARG VITE_CLIENT_ID=local-container-demo
ARG VITE_LOGIN_PUBLIC_KEY=
ARG VITE_API_BASE_URL=
ENV VITE_BASE=/ VITE_API_PREFIX=/api VITE_BUILD_MOCK=false VITE_OPEN_DEVTOOLS=false
RUN test -n "$VITE_CLIENT_ID" && pnpm build

FROM nginx:1.30-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682
RUN rm -rf /usr/share/nginx/html
COPY --from=build /app/dist /usr/share/nginx/html
COPY deploy/frontend/nginx.conf /etc/nginx/nginx.conf

EXPOSE 8080
USER 101:101
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD test -s /usr/share/nginx/html/index.html && wget -q -O /dev/null http://127.0.0.1:8080/healthz
ENTRYPOINT ["nginx"]
CMD ["-g", "daemon off;"]
