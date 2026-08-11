# Git Troubleshooting Rehberi

## 1. Yaygın Git Hataları

### 1.1 merge conflict Çözümü

**Durum:** İki branch aynı dosyada değişiklik yaptı.

```bash
# Conflict dosyalarını bul
git status
# "both modified: dosya.txt" görünür

# Conflict içeriğini gör
git diff dosya.txt
# <<<<<<< HEAD
# senin değişikliğin
# =======
# karşı tarafın değişikliği
# >>>>>>> branch-adi
```

**Çözüm:**
```bash
# 1. Dosyayı elle düzenle (<<<<<<<, =======, >>>>>>> işaretlerini kaldır)
vim dosya.txt

# 2. Düzenlendikten sonra
git add dosya.txt
git commit -m "merge conflict çözüldü"

# 3. Otomatik merge dene (çakışma yoksa)
git merge --abort           # Merge'i iptal et
git merge feature-branch    # Yeniden dene
```

### 1.2 Undo Last Commit

```bash
# Commit'i geri al, değişiklikleri koru
git reset --soft HEAD~1

# Commit'i geri al, staged changes'ı da geri al
git reset HEAD~1

# Her şeyi geri al (DİKKAT: kaybolur!)
git reset --hard HEAD~1
```

### 1.3 Yanlış Branch'e Commit

```bash
# Son commit'i geri al
git reset --soft HEAD~1

# Doğru branch'e geç
git checkout correct-branch

# Değişiklikleri buraya taşı
git stash
git checkout correct-branch
git stash pop

# Veya direkt cherry-pick
git cherry-pick <commit-hash>
```

### 1.4 Push Edilen Yanlış Commit

```bash
# Son commit'i geri al (force gerekli)
git push --force-with-lease origin main

# Daha güvenli alternatif: revert
git revert HEAD
git push origin main
```

---

## 2. Branch Yönetimi

### 2.1 Branch Oluşturma ve Değiştirme

```bash
# Yeni branch oluştur ve geç
git checkout -b feature/yeni-ozellik

# veya (yeni syntax)
git switch -c feature/yeni-ozellik

# Mevcut branch'leri listele
git branch -a

# Uzak branch'leri listele
git branch -r

# Branch sil
git branch -d feature/eski-branch

# Uzak branch sil
git push origin --delete feature/eski-branch
```

### 2.2 Branch Birleştirme (Merge vs Rebase)

```bash
# Merge (tarih korunur)
git checkout main
git merge feature-branch

# Rebase (temiz tarih)
git checkout feature-branch
git rebase main
git checkout main
git merge feature-branch  # fast-forward olur

# Squash merge (tüm commit'leri birleştir)
git checkout main
git merge --squash feature-branch
git commit -m "feature: yeni ozellik eklendi"
```

---

## 3. Stash İşlemleri

```bash
# Değişiklikleri geçici olarak sakla
git stash
git stash push -m "work in progress"

# Saklanan stash'leri listele
git stash list

# Stash'i geri yükle
git stash pop            # En son stash'i yükle ve sil
git stash apply stash@{2}  # Belirli stash'i yükle

# Stash sil
git stash drop stash@{0}

# Tüm stash'leri temizle
git stash clear
```

---

## 4. Commit Tarihçesi

### 4.1 Geçmişi Görüntüleme

```bash
# Son 10 commit
git log --oneline -10

# Detaylı log
git log --graph --oneline --all

# Belirli dosyanın geçmişi
git log --follow -p dosya.txt

# Belirli tarih aralığı
git log --since="2024-01-01" --until="2024-01-31"

# Belirli kullanıcı
git log --author="Ahmet"

# Diff göstererek
git log -p
```

### 4.2 Commit Değiştirme (amend)

```bash
# Son commit mesajını değiştir
git commit --amend -m "yeni commit mesajı"

# Son commit'e dosya ekle
git add unutulan-dosya.txt
git commit --amend --no-edit
```

---

## 5. Dosya İşlemleri

### 5.1 Take Dosya Silme/Yeniden Adlandırma

```bash
# Dosyayı git'den ve diskten sil
git rm dosya.txt

# Sadece git'den sil (diskte kalsın)
git rm --cached dosya.txt

# Dosyayı yeniden adlandır
git mv eski-ad.txt yeni-ad.txt
```

### 5.2 .gitignore

```bash
# Örnek .gitignore
*.log
*.tmp
node_modules/
.env
__pycache__/
*.pyc
.DS_Store
.vscode/
.idea/
dist/
build/
```

```bash
# Zaten takip edilen dosyayı ignoredan çıkar
git rm --cached dosya.txt
git commit -m "dosya.txt artık takip edilmiyor"
```

---

## 6. Remote İşlemleri

```bash
# Uzak depoları listele
git remote -v

# Yeni remote ekle
git remote add origin https://github.com/user/repo.git

# Remote URL değiştir
git remote set-url origin https://github.com/user/yeni-repo.git

# Push
git push origin main
git push -u origin main  # İlk push'ta upstream ayarla

# Fetch (uzak değişiklikleri çek, birleştirme)
git fetch origin

# Pull (fetch + merge)
git pull origin main

# Pull (fetch + rebase - daha temiz)
git pull --rebase origin main
```

---

## 7. Cherry-pick ve Diff

### 7.1 Cherry-pick

```bash
# Belirli bir commit'i current branch'e al
git cherry-pick <commit-hash>

# Birden fazla commit
git cherry-pick commit1 commit2

# Sadece değişiklikleri al (commit oluşturmadan)
git cherry-pick -n <commit-hash>
```

### 7.2 Diff Görüntüleme

```bash
# Working directory diff
git diff

# Staged diff
git diff --staged

# İki commit arası diff
git diff commit1 commit2

# İki branch arası diff
git diff main..feature-branch

# Belirli dosya
git diff dosya.txt

# Stat-only (sadece dosya adları)
git diff --stat
```

---

## 8. Git Alias ve Konfigürasyon

```bash
# Yararlı alias'lar
git config --global alias.st status
git config --global alias.co checkout
git config --global alias.br branch
git config --global alias.ci commit
git config --global alias.lg "log --oneline --graph --all"
git config --global alias.unstage "reset HEAD --"
git config --global alias.last "log -1 HEAD"
git config --global alias.visual "log --graph --oneline --decorate"

# İsim ve email
git config --global user.name "Adınız"
git config --global user.email "email@example.com"

# Varsayılan branch
git config --global init.defaultBranch main
```

---

## 9. Hızlı Kurtarma Senaryoları

| Durum | Komut |
|-------|-------|
| Son commit'i geri al | `git reset --soft HEAD~1` |
| Merge'i iptal et | `git merge --abort` |
| Rebase'i iptal et | `git rebase --abort` |
| Stash'i geri yükle | `git stash pop` |
| Yanlış branch'teyim | `git checkout doğru-branch` |
| Dosyayı geri yükle | `git checkout -- dosya.txt` |
| Tüm değişiklikleri sil | `git reset --hard HEAD` |
| Commit mesajı değiştir | `git commit --amend` |
