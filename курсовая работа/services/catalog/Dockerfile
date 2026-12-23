FROM php:8.4-apache
COPY catalog /var/www/services/catalog
COPY --from=api bonds.php /var/www/html/api/bonds.php
