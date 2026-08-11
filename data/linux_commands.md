# Linux Sistem Yönetimi Komutları

## 1. Disk Yönetimi

### 1.1 Disk Kullanımını Kontrol Etme

```bash
# Tüm diskleri göster
df -h

# Belirli dizin
du -sh /var/log/*

# En çok yer kaplayan 10 dizin
du -h --max-depth=1 / 2>/dev/null | sort -rh | head -10

# Inode kullanımı
df -i
```

### 1.2 Disk Doluluğu Çözümü

```bash
# 1. Büyük dosyaları bul
find / -type f -size +100M -exec ls -lh {} \; 2>/dev/null | sort -k5 -rh | head -20

# 2. Eski logları temizle
sudo journalctl --vacuum-size=100M
sudo find /var/log -name "*.gz" -delete
sudo find /var/log -name "*.old" -delete

# 3. Package cache temizle
# Ubuntu/Debian
sudo apt-get clean
sudo apt-get autoremove

# CentOS/RHEL
sudo yum clean all
sudo dnf clean all

# 4. Docker disk temizliği
docker system prune -a --volumes

# 5. Geçici dosyaları temizle
sudo find /tmp -type f -atime +7 -delete
sudo find /var/tmp -type f -atime +7 -delete

# 6. Eski kernel'leri kaldır (Ubuntu)
sudo apt-get purge $(dpkg -l 'linux-image-*' | grep '^ii' | awk '{print $2}' | grep -v $(uname -r | sed 's/-generic//') | head -5)
```

---

## 2. Bellek Yönetimi

### 2.1 Bellek Kullanımını Kontrol Etme

```bash
# Detaylı bellek bilgisi
free -h

# Süreç bazlı bellek kullanımı
ps aux --sort=-%mem | head -15

# vmstat ile izleme
vmstat 1 5  # Her saniye 5 kez örnekle

# slab bellek (kernel cache)
sudo slabtop
```

### 2.2 Swap Yönetimi

```bash
# Swap durumunu kontrol et
swapon --show
cat /proc/swaps

# Geçici swap sil (RAM yetersizliğinde)
sudo swapoff -a && sudo swapon -a

# Yeni swap dosyası oluştur
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

---

## 3. Süreç (Process) Yönetimi

### 3.1 Süreç Listeleme ve Arama

```bash
# Tüm süreçler
ps aux

# Ağ bağlantılı süreçler
ss -tlnp
# veya
netstat -tlnp

# Belirli isimle ara
pgrep -a nginx
# veya
ps aux | grep nginx

# En çok CPU kullanan 10 süreç
ps aux --sort=-%cpu | head -10

# En çok bellek kullanan 10 süreç
ps aux --sort=-%mem | head -10
```

### 3.2 Süreç Durdurma ve Öldürme

```bash
# Graceful durdurma
kill <PID>

# Zorla öldürme
kill -9 <PID>
kill -KILL <PID>

# İsme göre öldürme
pkill nginx
killall nginx

# Timeout ile öldürme
timeout 10 sleep 100  # 10 sn sonra öldür
```

### 3.3 arka plan Süreçleri

```bash
# arka plan'da çalıştır
nohup ./script.sh &

# Jobs listesi
jobs -l

# arka plan'a gönder (Ctrl+Z sonra)
bg

# Öne al
fg <job-id>

# Disown - terminal kapatılsa bile çalışsın
disown -h %1
```

---

## 4. Ağ Yönetimi

### 4.1 Ağ Durumunu Kontrol Etme

```bash
# IP adresleri
ip addr show
# veya eski
ifconfig

# Routing tablosu
ip route show

# DNS
cat /etc/resolv.conf
nslookup google.com
dig google.com

# Port tarama
nmap -sT localhost
# veya
ss -tlnp | grep :80
```

### 4.2 Ağ Testleri

```bash
# Ping
ping -c 4 google.com

# Traceroute
traceroute google.com
# veya
mtr google.com

# HTTP testi
curl -v http://example.com
curl -I https://example.com  # Sadece header'lar

# Port bağlantısı testi
nc -zv example.com 443
# veya
telnet example.com 443

# Bant genişliği ölçme
iperf3 -c server-ip
```

### 4.3 Firewall (iptables/ufw)

```bash
# UFW (Ubuntu)
sudo ufw status verbose
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw deny from 192.168.1.100

# iptables
sudo iptables -L -n -v
sudo iptables -A INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -A INPUT -s 192.168.1.0/24 -j DROP

# firewalld (CentOS/RHEL)
sudo firewall-cmd --list-all
sudo firewall-cmd --add-port=8080/tcp --permanent
sudo firewall-cmd --reload
```

---

## 5. Kullanıcı ve İzin Yönetimi

### 5.1 Kullanıcı İşlemleri

```bash
# Yeni kullanıcı oluştur
sudo useradd -m -s /bin/bash -G sudo yeni_kullanici
sudo passwd yeni_kullanici

# Kullanıcı sil
sudo userdel -r kullanici_adi

# Gruba ekle
sudo usermod -aG docker $USER
sudo usermod -aG sudo kullanici_adi

# Kullanıcı bilgisi
id kullanici_adi
groups kullanici_adi
```

### 5.2 Dosya İzinleri

```bash
# İzinleri değiştir
chmod 755 script.sh      # rwxr-xr-x
chmod 600 dosya.txt      # rw-------
chmod +x script.sh        # Çalıştırma izni

# Sahiplik değiştir
chown kullanici:grup dosya.txt
chown -R www-data:www-data /var/www/

# İzinleri recursive değiştir
chmod -R 755 /var/www/
```

### 5.3 sudo Ayarları

```bash
# sudoers düzenle (asla doğrudan düzenleme yapma!)
sudo visudo

# Kullanıcıya tüm yetki
kullanici_adi ALL=(ALL:ALL) ALL

# Şifresiz sudo (sadece güvenli ortamlarda)
kullanici_adi ALL=(ALL) NOPASSWD:ALL

# Belirli komut için sudo
kullanici_adi ALL=(ALL) NOPASSWD: /usr/bin/systemctl restart nginx
```

---

## 6. Servis Yönetimi (systemd)

### 6.1 Servis Kontrolü

```bash
# Durumunu kontrol et
sudo systemctl status nginx

# Başlat/Durdur/Yeniden Başlat
sudo systemctl start nginx
sudo systemctl stop nginx
sudo systemctl restart nginx

# Otomatik başlasın
sudo systemctl enable nginx
sudo systemctl disable nginx

# Reload (config değişikliği için)
sudo systemctl reload nginx
```

### 6.2 Servis Logları

```bash
# Son 50 satır
sudo journalctl -u nginx --no-pager -n 50

# Gerçek zamanlı
sudo journalctl -u nginx -f

# Tarih aralığı
sudo journalctl -u nginx --since "2024-01-01" --until "2024-01-02"

# Boot'tan beri
sudo journalctl -u nginx -b
```

### 6.3 Yeni Servis Oluşturma

```ini
# /etc/systemd/system/myservice.service
[Unit]
Description=My Application
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/myapp
ExecStart=/usr/bin/python3 /opt/myapp/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable myservice
sudo systemctl start myservice
```

---

## 7. Log Yönetimi

### 7.1 Sistem Logları

```bash
# Tüm loglar
sudo journalctl

# Sadece hatalar
sudo journalctl -p err

# Belirli servis
sudo journalctl -u nginx

# Boot logları
sudo journalctl -b

# Önceki boot
sudo journalctl -b -1
```

### 7.2 Log Dosyası Analizi

```bash
# 4xx/5xx hataları bul
awk '$9 ~ /^4/' /var/log/nginx/access.log | wc -l
awk '$9 ~ /^5/' /var/log/nginx/access.log | wc -l

# En çok istenen URL'ler
awk '{print $7}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20

# IP bazlı istek sayısı
awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -20

# Zaman bazlı analiz (saatlik)
awk '{print $4}' /var/log/nginx/access.log | cut -d: -f2 | sort | uniq -c
```

---

## 8. Cron Job Yönetimi

```bash
# Mevcut cron'ları listele
crontab -l

# Cron düzenle
crontab -e

# Cron formatı:
# dakika saat gün ay haftanın_günü komut
# */5 * * * *  her 5 dakikada bir
# 0 2 * * *    her gün saat 02:00'de
# 0 0 * * 1    her Pazartesi gece yarısı

# Örnekler:
# Her gün saat 3'te backup
0 3 * * * /opt/scripts/backup.sh >> /var/log/backup.log 2>&1

# Her 10 dakikada health check
*/10 * * * * curl -sf http://localhost:8080/health || systemctl restart myapp

# Log rotasyonu (her Pazartesi)
0 0 * * 1 find /var/log/myapp -name "*.log" -mtime +30 -delete
```

---

## 9. SSH ve Güvenlik

### 9.1 SSH Bağlantıları

```bash
# Aktif SSH bağlantılarını gör
who
w
last -a

# SSH logları
sudo grep "Accepted" /var/log/auth.log | tail -20
sudo grep "Failed" /var/log/auth.log | tail -20

# Brute force tespiti
sudo grep "Failed password" /var/log/auth.log | awk '{print $11}' | sort | uniq -c | sort -rn | head
```

### 9.2 Fail2Ban Kurulumu

```bash
sudo apt-get install fail2ban
sudo cp /etc/fail2ban/jail.conf /etc/fail2ban/jail.local

# /etc/fail2ban/jail.local
[sshd]
enabled = true
port = 22
filter = sshd
logpath = /var/log/auth.log
maxretry = 3
bantime = 3600
findtime = 600

sudo systemctl enable fail2ban
sudo systemctl start fail2ban

# Durumunu kontrol et
sudo fail2ban-client status sshd
```

---

## 10. Hızlı Teşhis Komutları

```bash
# Sistem bilgisi
uname -a
cat /etc/os-release
uptime

# Load average
uptime  # "load average: 1.23, 0.89, 0.76"

# Top 5 process
top -bn1 | head -15

# Disk I/O
iostat -x 1 5

# Network I/O
iftop  # veya nethogs

# Açık dosyalar
lsof | head -20

# USB aygıtları
lsusb

# PCI aygıtları
lspci
```
