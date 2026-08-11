# Docker Troubleshooting Rehberi

## 1. Docker Daemon Hataları

### 1.1 Cannot Connect to the Docker Daemon

**Hata Kodu:** `Cannot connect to the Docker daemon. Is the docker daemon running?`

**Nedenleri:**
- Docker servisi çalışmıyor
- Kullanıcı docker grubuna dahil değil
- Socket dosyasına erişim yok

**Çözüm Adımları:**

1. Docker servisini başlatın:
```bash
sudo systemctl start docker
```

2. Servisin otomatik başlamasını sağlayın:
```bash
sudo systemctl enable docker
```

3. Kullanıcınızı docker grubuna ekleyin:
```bash
sudo usermod -aG docker $USER
```

4. Grup değişikliğini aktif etmek için çıkış yapıp tekrar giriş yapın veya:
```bash
newgrp docker
```

5. Socket izinlerini kontrol edin:
```bash
ls -la /var/run/docker.sock
```

---

### 1.2 Docker Daemon Başlatılamadı

**Hata Kodu:** `Job for docker.service failed because the control process exited with error code`

**Çözüm Adımları:**

1. Hata günlüklerini kontrol edin:
```bash
sudo journalctl -u docker.service --no-pager -n 50
```

2. `/etc/docker/daemon.json` dosyasını kontrol edin:
```bash
cat /etc/docker/daemon.json
```

3. Geçersiz JSON varsa düzeltin veya dosyayı yeniden oluşturun:
```json
{
    "bip": "172.17.0.1/16",
    "dns": ["8.8.8.8", "8.8.4.4"],
    "log-driver": "json-file",
    "log-opts": {
        "max-size": "10m",
        "max-file": "3"
    }
}
```

4. Docker'ı yeniden başlatın:
```bash
sudo systemctl restart docker
```

---

## 2. Container Hataları

### 2.1 Container Başlatılamadı — Port Çakışması

**Hata Kodu:** `Bind for 0.0.0.0:80:80 failed: port is already allocated`

**Nedenleri:**
- Başka bir process aynı portu kullanıyor
- Önceki container hâlâ çalışıyor

**Çözüm Adımları:**

1. Portu kullanan process'i bulun:
```bash
sudo lsof -i :80
# veya
sudo netstat -tlnp | grep :80
# veya
sudo ss -tlnp | grep :80
```

2. İlgili process'i durdurun:
```bash
sudo kill -9 <PID>
```

3. Veya eski container'ı durdurup kaldırın:
```bash
docker ps -a
docker stop <container_id>
docker rm <container_id>
```

4. Farklı bir port kullanın:
```bash
docker run -p 8080:80 nginx
```

---

### 2.2 Container Çöküyor — CrashLoopBackOff

**Hata Kodu:** `Container has Restarting status` veya exit code 1, 137, 139

**Exit Code Anlamları:**
- **Exit Code 1:** Uygulama hatası (genellikle kod kaynaklı)
- **Exit Code 137:** OOM Killer tarafından kill edildi (bellek yetersiz)
- **Exit Code 139:** Segmentation fault (hatalı bellek erişimi)
- **Exit Code 143:** SIGTERM ile temiz kapatma

**Çözüm Adımları:**

1. Container loglarını kontrol edin:
```bash
docker logs <container_id>
docker logs --tail 100 --follow <container_id>
```

2. Bellek durumunu kontrol edin:
```bash
docker stats <container_id>
```

3. Bellek limiti ekleyin:
```bash
docker run -m 512m --memory-swap 512m nginx
```

4. Container içine girerek test edin:
```bash
docker exec -it <container_id> /bin/bash
```

---

### 2.3 Container İçinde DNS Çözümlemiyor

**Hata Kodu:** `Could not resolve host`

**Çözüm Adımları:**

1. Docker DNS ayarlarını kontrol edin:
```bash
cat /etc/resolv.conf
```

2. `/etc/docker/daemon.json` dosyasına DNS ekleyin:
```json
{
    "dns": ["8.8.8.8", "8.8.4.4", "1.1.1.1"]
}
```

3. Docker'ı yeniden başlatın:
```bash
sudo systemctl restart docker
```

4. Belirli bir container için DNS ayarlayın:
```bash
docker run --dns 8.8.8.8 --dns 8.8.4.4 ubuntu
```

---

## 3. Docker Image Hataları

### 3.1 Image İndirilemedi

**Hata Kodu:** `Error response from daemon: Get https://registry-1.docker.io/v2/`

**Çözüm Adımları:**

1. İnternet bağlantınızı kontrol edin:
```bash
ping google.com
```

2. Proxy ayarlarını yapılandırın:
```bash
export HTTP_PROXY="http://proxy.example.com:8080"
export HTTPS_PROXY="http://proxy.example.com:8080"
```

3. Docker daemon proxy ayarları (`/etc/docker/daemon.json`):
```json
{
    "http-proxy": "http://proxy.example.com:8080",
    "https-proxy": "http://proxy.example.com:8080",
    "no-proxy": "localhost,127.0.0.1"
}
```

4. Mirror registry kullanın:
```json
{
    "registry-mirrors": ["https://mirror.gcr.io"]
}
```

---

### 3.2 Disk Alanı Yetersiz

**Hata Kodu:** `no space left on device`

**Çözüm Adımları:**

1. Docker disk kullanımını kontrol edin:
```bash
docker system df
docker system df -v
```

2. Kullanılmayan image'ları temizleyin:
```bash
docker image prune -a
```

3. Durdurulmuş container'ları temizleyin:
```bash
docker container prune
```

4. Tüm kullanılmayan kaynakları temizleyin:
```bash
docker system prune -a --volumes
```

5. Belirli bir image'ı silin:
```bash
docker rmi <image_name>:<tag>
```

---

## 4. Docker Compose Hataları

### 4.1 Compose Dosyası Hatası

**Hata Kodu:** `yaml.scanner.ScannerError` veya `docker-compose config` başarısız

**Çözüm Adımları:**

1. YAML syntax kontrolü yapın:
```bash
docker-compose config
```

2. Girinti hatalarını kontrol edin (2 boşluk kullanın):
```yaml
# Doğru
services:
  web:
    image: nginx

# Yanlış
services:
web:
  image: nginx
```

3. Versiyon kontrolü yapın:
```yaml
version: '3.8'
```

---

### 4.2 Servisler Arası Bağlantı Hatası

**Hata Kodu:** `Name or service not known` veya `Connection refused`

**Çözüm Adımları:**

1. Servis adlarını kontrol edin — Docker Compose içindeki servis adı kullanılır:
```python
# Python kodunda
import requests
response = requests.get("http://web:80")  # "web" servis adı
```

2. Container'ların aynı network'te olduğunu doğrulayın:
```bash
docker network ls
docker network inspect <network_name>
```

3. Servis bağımlılıklarını tanımlayın:
```yaml
services:
  db:
    image: postgres:15
    environment:
      POSTGRES_PASSWORD: secret

  web:
    image: myapp
    depends_on:
      - db
    environment:
      DATABASE_URL: postgresql://postgres:secret@db:5432/mydb
```

---

## 5. Nginx Hataları

### 5.1 502 Bad Gateway

**Neden:** Backend servisi çalışmıyor veya yanlış portta dinleniyor.

**Çözüm Adımları:**

1. Backend servisin çalıştığını kontrol edin:
```bash
curl http://localhost:8000/health
docker ps
```

2. Nginx config dosyasını kontrol edin:
```bash
cat /etc/nginx/conf.d/default.conf
nginx -t
```

3. Proxy pass adresini doğru yapılandırın:
```nginx
server {
    listen 80;
    server_name example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

4. Nginx'i yeniden başlatın:
```bash
sudo systemctl restart nginx
```

---

### 5.2 413 Request Entity Too Large

**Neden:** Yüklenen dosya boyutu Nginx'in izin verdiğinden büyük.

**Çözüm:**

1. Nginx config'e `client_max_body_size` ekleyin:
```nginx
http {
    client_max_body_size 50M;

    server {
        listen 80;
        # ...
    }
}
```

2. Nginx'i yeniden başlatın:
```bash
sudo nginx -t && sudo systemctl restart nginx
```

---

### 5.3 403 Forbidden

**Neden:** Dosya izinleri yanlış veya index dosyası yok.

**Çözüm Adımları:**

1. Dosya izinlerini kontrol edin:
```bash
ls -la /var/www/html/
```

2. Doğru izinleri ayarlayın:
```bash
sudo chown -R www-data:www-data /var/www/html/
sudo chmod -R 755 /var/www/html/
```

3. Nginx config'deki root yolunu kontrol edin:
```nginx
server {
    listen 80;
    root /var/www/html;
    index index.html index.htm;
}
```

---

## 6. Networking Hataları

### 6.1 Docker Bridge Network Sorunları

**Çözüm Adımları:**

1. Mevcut network'leri listele:
```bash
docker network ls
```

2. Yeni bir network oluştur:
```bash
docker network create mynetwork
```

3. Container'ı belirli bir network'e bağla:
```bash
docker run -d --name mycontainer --network mynetwork nginx
```

4. Container'ı mevcut bir network'e ekle:
```bash
docker network connect mynetwork existing_container
```

5. DNS çözümlemesini test edin:
```bash
docker exec -it mycontainer nslookup other_container
```

---

## 7. Performans ve Kaynak Yönetimi

### 7.1 Bellek Kullanımını İzleme

```bash
# Tüm container'ların real-time bellek kullanımı
docker stats

# Belirli bir container
docker stats <container_id>

# En çok bellek kullanan container'ları sırala
docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}" | sort -k2 -h
```

### 7.2 CPU Kullanımını İzleme

```bash
# CPU limiti ile çalıştırma
docker run --cpus="1.5" nginx

# CPU ağırlığı ile çalıştırma
docker run --cpu-shares=512 nginx
```

### 7.3 Disk IO İzleme

```bash
# Container disk kullanımını kontrol et
docker system df -v

# Volume boyutlarını kontrol et
docker system df -v | grep Volume
```

---

## 8. Güvenlik Sorunları

### 8.1 Root Kullanıcıyla Çalışma

**Risk:** Container'da root kullanmak güvenlik açığı yaratır.

**Çözüm:**

1. Dockerfile'da non-root kullanıcı tanımlayın:
```dockerfile
FROM node:18-alpine
RUN addgroup -g 1001 -S appgroup
RUN adduser -S appuser -u 1001
USER appuser
WORKDIR /app
COPY --chown=appuser:appgroup . .
CMD ["node", "server.js"]
```

2. Çalışan container'da kullanıcı kontrolü:
```bash
docker exec <container_id> whoami
```

---

## 9. Debug Teknikleri

### 9.1 Container İçinde Debug

```bash
# Interactive shell aç
docker exec -it <container_id> /bin/bash

# Olmayan bir shell ile debug
docker exec -it <container_id> sh

# Container'ın çalıştığını kontrol et
docker inspect <container_id>
```

### 9.2 Log Analizi

```bash
# Son N satır log
docker logs --tail 50 <container_id>

# Zaman damgalı loglar
docker logs --timestamps <container_id>

# Belirli bir zaman aralığındaki loglar
docker logs --since 2024-01-01T10:00:00 --until 2024-01-01T11:00:00 <container_id>
```

### 9.3 Ağ Debug

```bash
# Container ağ yapılandırmasını kontrol et
docker inspect <container_id> | grep -A 20 "NetworkSettings"

# Container içinden ping testi
docker exec -it <container_id> ping 8.8.8.8

# Port bağlantısını test et
docker exec -it <container_id> nc -zv localhost 80
```

---

## 10. Yaygın En İyi Uygulamalar

1. **Multi-stage build** kullanarak image boyutunu küçültün
2. **.dockerignore** dosyası oluşturarak gereksiz dosyaları hariç tutun
3. **Health check** tanımlayarak container durumunu izleyin
4. **Resource limits** koyarak container'ların tüm kaynakları tüketmesini önleyin
5. **Volume** kullanarak verileri kalıcı hale getirin
6. **Docker Compose** ile çoklu servisleri yönetin
7. **Log management** için log driver'larını yapılandırın
8. **Image scanning** ile güvenlik açıklarını tespit edin
