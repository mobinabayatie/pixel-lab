
# Stage 1: Static assets
FROM nginx:stable-alpine AS builder

WORKDIR /build

COPY index.html .

# Stage 2: Runtime
FROM nginxinc/nginx-unprivileged:stable-alpine

COPY --from=builder /build/index.html /usr/share/nginx/html/index.html

COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080

USER 101

CMD ["nginx", "-g", "daemon off;"]
