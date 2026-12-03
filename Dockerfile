FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS member
WORKDIR /app
COPY client-front-end/package*.json ./
RUN npm ci --no-fund --no-audit
COPY client-front-end/ ./
RUN npm run build

FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS admin
WORKDIR /app
ENV VUE_APP_ADMIN_BASE=/admin/
COPY admin-front-end/package*.json ./
RUN npm ci --no-fund --no-audit
COPY admin-front-end/ ./
RUN npm run build

FROM nginx:1.30.8-alpine@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3
ARG RELEASE_SHA
LABEL org.opencontainers.image.revision="$RELEASE_SHA"
COPY --from=member /app/dist/ /usr/share/nginx/html/
COPY --from=admin /app/dist/ /usr/share/nginx/html/admin/
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY deploy/nginx-main.conf /etc/nginx/nginx.conf
USER 101:101
ENTRYPOINT ["nginx", "-g", "daemon off;"]
CMD []
