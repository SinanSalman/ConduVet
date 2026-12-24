FROM node:20-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm ci --include=dev
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --chmod=755 40-trusted-proxy.sh /docker-entrypoint.d/40-trusted-proxy.sh
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
