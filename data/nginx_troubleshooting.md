# Nginx Troubleshooting Rehberi

## 1. Yaygın HTTP Hataları

### 1.1 403 Forbidden

**Neden:** Dosya izinleri yanlış, index dosyası yok veya dizin listeleme kapalı.

**Çözüm Adımları:**

1. Dosya izinlerini kontrol edin:
```bash
ls -la /var/www/html/
# Çıktı: -rw-r--r-- 1 www-data www-data 1234 ... index.html  ← olmali
```

2. Doğru izinleri ayarlayın:
```bash
sudo chown -R www-data:www-data /var/www/html/
sudo chmod -R 755 /var/www/html/
```

3. Nginx config'deki root yolunu doğrulayın:
```nginx
server {
    listen 80;
    root /var/www/html;
    index index.html index.htm;
}
```

4. SELinux açıksa (CentOS/RHEL):
```bash
sudo restorecon -Rv /var/www/html/
sudo setsebool -P httpd_read_user_content 1
```

5. Nginx'i yeniden başlatın:
```bash
sudo nginx -t && sudo systemctl restart nginx
```

---

### 1.2 502 Bad Gateway

**Neden:** Backend servisi çalışmıyor veya yanlış portta dinleniyor.

**Çözüm Adımları:**

1. Backend servisin çalıştığını kontrol edin:
```bash
# Backend portu dinleniyor mu?
curl -I http://127.0.0.1:8000/health
ss -tlnp | grep :8000
```

2. Backend process'ini kontrol edin:
```bash
systemctl status myapp
ps aux | grep gunicorn
# veya
pm2 list  # Node.js için
```

3. Nginx loglarını kontrol edin:
```bash
sudo tail -f /var/log/nginx/error.log
# Aşağıdaki hatayı arayın: "connect() failed (111: Connection refused)"
```

4. Proxy_pass ayarını doğrulayın:
```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

5. Socket dosyası yolunu kontrol edin (gunicorn için):
```bash
# Gunicorn socket dosyası var mı?
ls -la /run/gunicorn.sock
# Yoksa gunicorn'ı başlatın:
sudo gunicorn --workers 3 --bind unix:/run/gunicorn.sock myapp:app
```

---

### 1.3 504 Gateway Timeout

**Neden:** Backend servisi çok uzun sürüyor, timeout düşmüş.

**Çözüm Adımları:**

1. Backend yanıt süresini test edin:
```bash
time curl -s http://127.0.0.1:8000/slow-endpoint
```

2. Nginx timeout değerlerini artırın:
```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_connect_timeout 60s;
    proxy_send_timeout 60s;
    proxy_read_timeout 300s;  # 5 dakikaya artır
}
```

3. Uzun süren sorguları veritabanında optimize edin:
```sql
-- Yavaş sorguları bul
EXPLAIN ANALYZE SELECT * FROM orders WHERE status = 'pending';
```

---

### 1.4 413 Request Entity Too Large

**Neden:** Yüklenen dosya boyutu `client_max_body_size` değerinden büyük.

**Çözüm:**

```nginx
http {
    client_max_body_size 50M;  # 50MB'a kadar izin ver

    # Veya location bazında:
    location /upload {
        client_max_body_size 100M;
        proxy_pass http://backend;
    }
}
```

```bash
sudo nginx -t && sudo systemctl restart nginx
```

---

### 1.5 499 Client Closed Request

**Neden:** İstemci (tarayıcı/uygulama) sunucu yanıtı beklemeden bağlantıyı kesti.

**Çözüm:**
```nginx
# Proxy timeoutları artırın
proxy_read_timeout 300s;
proxy_send_timeout 300s;

# veya fastcgi için
fastcgi_read_timeout 300s;
```

---

## 2. SSL/TLS Hataları

### 2.1 SSL Sertifika Hatası

**Hata:** `SSL_ERROR_RX_RECORD_TOO_LONG` veya tarayıcıda sertifika uyarısı

**Çözüm Adımları:**

1. Sertifika dosyalarını kontrol edin:
```bash
sudo ls -la /etc/letsencrypt/live/example.com/
# fullchain.pem ve privkey.pem olmalı

# Sertifika geçerliliğini kontrol edin
sudo openssl x509 -in /etc/letsencrypt/live/example.com/fullchain.pem -text -noout | grep -A2 "Validity"
```

2. SSL config'i doğrulayın:
```nginx
server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;

    # Modern SSL ayarları
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers off;
}
```

3. HTTP → HTTPS yönlendirmesi:
```nginx
server {
    listen 80;
    server_name example.com;
    return 301 https://$host$request_uri;
}
```

---

### 2.2 Let's Encrypt Yenileme

```bash
# Sertifikanın son kullanma tarihini kontrol et
sudo certbot certificates

# Manuel yenileme
sudo certbot renew --dry-run

# Otomatik yenileme (cron)
sudo crontab -e
# Ekle:
0 0 1 * * certbot renew --post-hook "systemctl reload nginx"
```

---

## 3. Performans Optimizasyonu

### 3.1 Gzip Sıkıştırma

```nginx
http {
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types text/plain text/css application/json application/javascript
               text/xml application/xml application/xml+rss text/javascript;
    gzip_min_length 256;
}
```

### 3.2 Önbellekleme (Caching)

```nginx
# Statik dosyalar için önbellek
location ~* \.(jpg|jpeg|png|gif|ico|css|js|woff2)$ {
    expires 30d;
    add_header Cache-Control "public, immutable";
}

# API yanıtları için kısa önbellek
location /api/ {
    proxy_pass http://backend;
    add_header Cache-Control "public, max-age=60";
}
```

### 3.3 Rate Limiting

```nginx
http {
    # Zone tanımla
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=api burst=20 nodelay;
            proxy_pass http://backend;
        }
    }
}
```

---

## 4. Logging ve Debug

### 4.1 Log Seviyelerini Ayarlama

```nginx
error_log /var/log/nginx/error.log warn;  # debug, info, notice, warn, error, crit, alert, emerg

http {
    access_log /var/log/nginx/access.log combined;
}
```

### 4.2 Custom Log Formatı

```nginx
log_format detailed '$remote_addr - $remote_user [$time_local] '
                    '"$request" $status $body_bytes_sent '
                    '"$http_referer" "$http_user_agent" '
                    '$request_time $upstream_response_time';

access_log /var/log/nginx/access.log detailed;
```

### 4.3 Gerçek Zamanlı Log İzleme

```bash
# Son 100 satır
tail -100 /var/log/nginx/access.log

# Hata loglarını filtrele
tail -f /var/log/nginx/error.log | grep -v "upstream"

# Belirli bir URL'i filtrele
tail -f /var/log/nginx/access.log | grep "/api/users"

# 5xx hataları filtrele
awk '$9 ~ /^5/' /var/log/nginx/access.log
```
