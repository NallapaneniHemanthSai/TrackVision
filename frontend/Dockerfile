# syntax=docker/dockerfile:1

# ------------------------------ build ------------------------------
FROM node:20-slim AS build

# Baked into the static bundle at build time. The browser (running on the host)
# uses this to reach the backend, so it must be a host-reachable URL -- not the
# compose-internal service name.
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ------------------------------ serve ------------------------------
FROM nginx:1.27-alpine AS serve
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
