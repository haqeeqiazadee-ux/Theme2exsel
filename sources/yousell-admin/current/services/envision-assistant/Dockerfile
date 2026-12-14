# envision-assistant: LangGraph.js service over yousell-admin src/lib modules (bundled in place).
# Build from the REPOSITORY ROOT so esbuild can read src/lib without copies in git:
#   docker build -f services/envision-assistant/Dockerfile -t envision-assistant .
# The build context is narrowed by services/envision-assistant/Dockerfile.dockerignore (BuildKit
# per-Dockerfile ignore): only src/lib and this service enter it; no .env file can.
# No secrets in the image: configuration arrives as runtime environment variables.
FROM node:22-slim AS build
WORKDIR /build/services/envision-assistant
COPY services/envision-assistant/package.json services/envision-assistant/package-lock.json ./
RUN npm ci --no-audit --no-fund --loglevel=error
COPY services/envision-assistant/build.mjs services/envision-assistant/tsconfig.json ./
COPY services/envision-assistant/config ./config
COPY services/envision-assistant/src ./src
COPY src/lib /build/src/lib
COPY packages/exsel-scope-manifest/src /build/packages/exsel-scope-manifest/src
RUN node build.mjs && npm prune --omit=dev --no-audit --no-fund --loglevel=error

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /build/services/envision-assistant/package.json ./
COPY --from=build /build/services/envision-assistant/node_modules ./node_modules
COPY --from=build /build/services/envision-assistant/dist ./dist
USER node
EXPOSE 8787
CMD ["node", "dist/bootstrap.mjs"]
