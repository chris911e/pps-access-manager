# The result is the same for every platform, so build it only once.
FROM --platform=$BUILDPLATFORM node:26-bookworm-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . ./
RUN npm run build


FROM nginxinc/nginx-unprivileged:1.30-alpine

# Where API requests go. No slash at the end.
ENV BACKEND_URL=http://backend:8000 \
    NGINX_ENVSUBST_FILTER=^BACKEND_URL$

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
