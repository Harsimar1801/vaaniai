FROM node:22.16.0-alpine3.21 AS build
WORKDIR /srv
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM build AS test
CMD ["npm","test"]

FROM nginx:1.28.0-alpine AS runtime
COPY infrastructure/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /srv/dist /usr/share/nginx/html
