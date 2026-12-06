FROM php:8.4-cli-alpine
RUN apk add --no-cache postgresql-dev git unzip \
    && docker-php-ext-install pdo_pgsql
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
WORKDIR /app
COPY composer.json composer.lock ./
RUN composer install --no-interaction --no-progress --no-scripts
COPY . .
RUN composer dump-autoload --optimize \
    && adduser -D app
USER app
EXPOSE 3000
CMD ["php", "-S", "0.0.0.0:3000", "-t", "public"]
