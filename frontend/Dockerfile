# Production image for the frontend: build the SPA, then serve it with nginx.
# Dev still uses the node image in docker-compose.yml; this file is only used by
# docker-compose.prod.yml.

# --- Stage 1: build the static bundle ---
FROM node:24-alpine AS build

WORKDIR /app

# VITE_APP_NAME is baked in at build time (Vite only inlines VITE_* vars during
# the build). Placeholder name until a brand is chosen.
ARG VITE_APP_NAME="Surplus Food"
ENV VITE_APP_NAME=${VITE_APP_NAME}

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# --- Stage 2: serve with nginx ---
FROM nginx:1.27-alpine

# Serve the built SPA and proxy /api to the backend container.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
