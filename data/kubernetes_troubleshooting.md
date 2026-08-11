# Kubernetes Troubleshooting Rehberi

## 1. Pod Hataları

### 1.1 CrashLoopBackOff

**Durum:** Pod defalarca crash edip yeniden başlıyor.

**Teşhis:**
```bash
# Pod loglarını kontrol et
kubectl logs <pod-name>
kubectl logs --previous <pod-name>  # Önceki crash logları

# Pod durumunu detaylı gör
kubectl describe pod <pod-name>
# "Events" bölümüne bak — OOMKilled, Error, BackOff gibi durumları ara
```

**Olası Nedenler ve Çözümleri:**

| Neden | Belirti | Çözüm |
|-------|---------|-------|
| OOMKilled | `Last State: Terminated, Reason: OOMKilled` | Memory limiti artırın |
| Uygulama hatası | `Error`, `Traceback` logları | Kodu düzeltin |
| Yanlış health check | `Readiness probe failed` | Probe config'ini düzeltin |
| Eksik bağımlılık | `command not found`, `No such file` | Dockerfile'ı düzeltin |

**Memory Limiti Artırma:**
```yaml
resources:
  limits:
    memory: "512Mi"   # 256Mi → 512Mi
  requests:
    memory: "256Mi"
```

**Health Check Düzeltme:**
```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 30   # Uygulamanın başlaması için bekle
  periodSeconds: 10
  failureThreshold: 3       # 3 başarısızlıktan sonra restart
```

---

### 1.2 ImagePullBackOff

**Durum:** Container image'ı çekilemiyor.

**Teşhis:**
```bash
kubectl describe pod <pod-name>
# Events: "Failed to pull image" mesajını ara

# Image adını kontrol et
kubectl get pod <pod-name> -o jsonpath='{.spec.containers[*].image}'
```

**Çözüm Adımları:**
```bash
# 1. Image adını doğrula
docker pull <image-name>:<tag>

# 2. Private registry ise secret oluştur
kubectl create secret docker-registry regcred \
    --docker-server=<registry-url> \
    --docker-username=<username> \
    --docker-password=<password>

# Deployment'a secret ekle
spec:
  template:
    spec:
      imagePullSecrets:
        - name: regcred

# 3. Minikube'ta local registry
minikube addons enable registry
docker build -t localhost:5000/myapp:v1 .
docker push localhost:5000/myapp:v1
```

---

### 1.3 Pod Pending Durumda

**Durum:** Pod başlatılamıyor, "Pending" kalıyor.

**Teşhis:**
```bash
kubectl describe pod <pod-name>
# Events: "Insufficient cpu", "Insufficient memory", "no nodes match" ara

# Node durumunu kontrol et
kubectl get nodes
kubectl describe node <node-name> | grep -A5 "Allocated resources"
```

**Çözüm:**
```bash
# Kaynak yetersizliği → Request/limiti azalt
# Node selector hatası → Label'ları kontrol et
kubectl get nodes --show-labels

# Taint kontrolü
kubectl describe node <node-name> | grep Taint
# taint varsa toleration ekle veya taint'i kaldır
kubectl taint nodes <node-name> key=value:NoSchedule-
```

---

## 2. Servis ve Ağ Hataları

### 2.1 Servise Erişilemiyor

**Teşhis:**
```bash
# Service'i kontrol et
kubectl get svc
kubectl describe svc <service-name>

# Endpoints var mı?
kubectl get endpoints <service-name>

# Pod'lar doğru label'a sahip mi?
kubectl get pods -l app=<label>
```

**Çözüm Adımları:**
```bash
# 1. Selector uyumluluğunu kontrol et
# Service selector: app=nginx
# Pod label: app=nginx  ← EŞLEŞMELİ

# 2. Container portu doğru mu?
kubectl get pod <pod-name> -o jsonpath='{.spec.containers[*].ports[*].containerPort}'

# 3. Internal DNS çözümlemesini test et
kubectl run test --image=busybox --rm -it -- nslookup <service-name>

# 4. Pod'un kendi içinde test et
kubectl exec -it <pod-name> -- curl -s http://localhost:8080/health
```

---

### 2.2 Ingress Çalışmıyor

**Teşhis:**
```bash
kubectl get ingress
kubectl describe ingress <ingress-name>

# Ingress controller çalışıyor mu?
kubectl get pods -n ingress-nginx
```

**Çözüm:**
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myingress
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  ingressClassName: nginx   # ← Bu alan önemli
  tls:
    - hosts:
        - example.com
      secretName: example-tls
  rules:
    - host: example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: my-service
                port:
                  number: 80
```

---

### 2.3 DNS Çözümleme Hatası

```bash
# CoreDNS pod'larını kontrol et
kubectl get pods -n kube-system -l k8s-app=kube-dns

# DNS testi
kubectl run dnstest --image=busybox --rm -it -- nslookup kubernetes.default
# "Address 1: 10.96.0.10 kube-dns.kube-system.svc.cluster.local" görmelisin

# CoreDNS loglarını kontrol et
kubectl logs -n kube-system -l k8s-app=kube-dns
```

---

## 3. Deployment Güncelleme ve Geri Alma

### 3.1 Rolling Update

```bash
# Image güncelle
kubectl set image deployment/myapp myapp=myapp:v2

# Güncelleme durumunu izle
kubectl rollout status deployment/myapp

# Geçmiş
kubectl rollout history deployment/myapp
```

### 3.2 Hatalı Deploy'da Geri Alma

```bash
# Son başarılı sürüme geri dön
kubectl rollout undo deployment/myapp

# Belirli bir sürüme geri dön
kubectl rollout undo deployment/myapp --to-revision=2
```

---

## 4. Debug ve Log Analizi

### 4.1 Pod İçine Girme

```bash
# Shell varsa
kubectl exec -it <pod-name> -- /bin/bash

# Shell yoksa
kubectl exec -it <pod-name> -- /bin/sh

# Birden fazla container varsa
kubectl exec -it <pod-name> -c <container-name> -- /bin/bash
```

### 4.2 Log İzleme

```bash
# Tüm pod'ların logları
kubectl logs -l app=myapp --all-containers=true

# Önceki pod logları (crash sonrası)
kubectl logs <pod-name> --previous

# Gerçek zamanlı izleme
kubectl logs -f <pod-name>

# Zaman damgalı
kubectl logs --timestamps <pod-name>
```

### 4.3 Resource Kullanımı

```bash
# Tüm node'lar
kubectl top nodes

# Tüm pod'lar
kubectl top pods

# Belirli pod
kubectl top pod <pod-name> --containers
```

---

## 5. Yaygın Kubectl Kısayolları

```bash
# Tüm kaynakları listele
kubectl get all -n <namespace>

# YAML çıktısı al
kubectl get pod <pod-name> -o yaml

# JSON path sorgulama
kubectl get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.phase}{"\n"}{end}'

# Label bazlı filtreleme
kubectl get pods -l app=nginx,environment=production

# Field selector
kubectl get pods --field-selector status.phase=Running

# Tüm namespace'leri listele
kubectl get ns

# Cluster bilgisi
kubectl cluster-info
kubectl config get-contexts
```
