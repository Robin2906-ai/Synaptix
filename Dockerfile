FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG NEXT_PUBLIC_API_URL=/api
ARG NEXT_PUBLIC_SYNAPTIX_BETA_MODE=1
ARG NEXT_PUBLIC_SYNAPTIX_STREAM=0
ARG NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE=0
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL NEXT_PUBLIC_SYNAPTIX_BETA_MODE=$NEXT_PUBLIC_SYNAPTIX_BETA_MODE NEXT_PUBLIC_SYNAPTIX_STREAM=$NEXT_PUBLIC_SYNAPTIX_STREAM NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE=$NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build && npm prune --omit=dev --ignore-scripts
FROM node:24-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node:node /app/package*.json ./
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/.next ./.next
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0", "--port", "3000"]
