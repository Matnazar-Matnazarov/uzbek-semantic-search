# Serverga o'rnatish (deployment)

Bu yo'riqnoma Linux serverda ilovani noldan ishga tushirish, sozlash, zaxira nusxa olish va muammolarni hal qilish uchun.

## 1. Talablar

| Resurs | Minimal | Tavsiya |
|---|---|---|
| OS | Docker ishlaydigan istalgan 64-bit Linux (Ubuntu 22.04+, Debian 12+, RHEL 9+) | — |
| Docker | Docker Engine 24+ va Docker Compose v2.24+ (`docker compose` buyrug'i) | eng so'nggi barqaror versiya |
| CPU | 2 yadro | 4+ yadro (indekslash tezroq) |
| RAM | 4 GB bo'sh (web va worker modelni alohida yuklaydi: ~0.7–1.1 GB har biri) | 6+ GB |
| Disk | 6 GB bo'sh (ilova image'i ~2.3 GB, PostgreSQL va Caddy image'lari, model ~0.5 GB, PDF va baza) | 10+ GB |
| Internet | faqat birinchi ishga tushishda (image'lar va model yuklanadi) | — |

Docker va `make` o'rnatilmagan bo'lsa (Ubuntu/Debian misolida):

```bash
sudo apt install -y make git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # keyin tizimdan chiqib qayta kiring
docker compose version            # v2.24 yoki undan yuqori bo'lishi kerak
```

Python, PostgreSQL, pgvector yoki boshqa kutubxonalarni qo'lda o'rnatish **shart emas** — hammasi konteynerlar ichida.

## 2. O'rnatish

### 2.1. Lokal yoki ichki tarmoqda (bitta buyruq)

```bash
git clone https://github.com/Matnazar-Matnazarov/uzbek-semantic-search.git
cd uzbek-semantic-search
make up
```

`make up`:
1. `.env` yo'q bo'lsa, uni `.env.example` dan yaratadi (huquqlari `600`) va `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` ga tasodifiy qiymat yozadi. Mavjud `.env` dagi qiymatlar o'zgartirilmaydi, faqat `change-me...` ko'rinishidagi namunaviy qiymatlar almashtiriladi;
2. `.env` ga `COMPOSE_FILE=docker-compose.yml` (lokal rejim) yozadi;
3. `docker compose up -d --build --remove-orphans` ni bajaradi;
4. `web` konteyneri `healthy` bo'lguncha kutadi va manzilni chiqaradi.

Brauzerda: `http://<server-ip>:8000/` (port `.env` dagi `APP_PORT` orqali o'zgaradi).

### 2.2. Production: Caddy va avtomatik HTTPS

Shartlar: domenning DNS `A` (va/yoki `AAAA`) yozuvi serverga qaragan, 80 va 443 portlar internetdan ochiq.

```bash
make prod DOMAIN=search.example.uz
```

`make prod` `.env` ga quyidagilarni yozadi va ilovani Caddy orqasida ishga tushiradi:

| O'zgaruvchi | Qiymat |
|---|---|
| `COMPOSE_FILE` | `docker-compose.yml:docker-compose.prod.yml` |
| `SITE_ADDRESS` | `search.example.uz` |
| `DJANGO_ALLOWED_HOSTS` | `search.example.uz` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://search.example.uz` |
| `DJANGO_HTTPS` | `1` (CSRF va xabar cookie'lari faqat HTTPS orqali) |

`docker-compose.prod.yml` asosiy faylga qo'shimcha qatlam:
- `caddy` servisi (`caddy:2-alpine`) 80/443 portlarni egallaydi va [deploy/Caddyfile](../deploy/Caddyfile) bo'yicha so'rovlarni `web:8000` ga uzatadi. Sertifikat va kalitlar `caddy_data` volume'ida saqlanadi;
- `web` servisining porti tashqariga **ochilmaydi** (`ports: !reset []`), ilovaga faqat Caddy orqali kiriladi;
- `web` ga `DJANGO_BEHIND_PROXY=1` beriladi: Django HTTPS so'rovni Caddy yuborgan `X-Forwarded-Proto` sarlavhasi orqali taniydi;
- Caddy `web` konteyneri `healthy` bo'lgandan keyingina ishga tushadi.

Caddy HTTP'ni HTTPS'ga avtomatik yo'naltiradi, javoblarni `zstd`/`gzip` bilan siqadi, `Server` sarlavhasini olib tashlaydi va so'rov hajmini `MAX_REQUEST_BODY` (standart `520MB` = 10 ta × 50 MB + zaxira) bilan cheklaydi.

Domen bo'lmasa (masalan, ichki tarmoqda IP orqali): `make prod`. Bunda `SITE_ADDRESS=:80` bo'ladi va Caddy oddiy HTTP beradi. Keyinroq domen qo'shish: `make prod DOMAIN=...`.

Tanlangan rejim `.env` dagi `COMPOSE_FILE` da saqlanadi, shuning uchun keyingi `make logs`, `make backup` yoki oddiy `docker compose ps` ham shu rejimda ishlaydi. Lokal rejimga qaytish: `make up` (Caddy konteyneri o'chiriladi).

### 2.3. Make'siz

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # DJANGO_SECRET_KEY uchun
# .env da DJANGO_SECRET_KEY va POSTGRES_PASSWORD ni o'zgartiring
docker compose up -d --build
# production: .env da COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml,
# SITE_ADDRESS, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_HTTPS=1
```

## 3. Ishga tushish jarayonida nima bo'ladi

1. `db` (PostgreSQL 17 + pgvector) ishga tushadi; `healthcheck` (`pg_isready`) muvaffaqiyatli bo'lmaguncha boshqa servislar kutadi.
2. `setup` servisi:
   - bazaga ulanishni kutadi (qo'shimcha himoya, 2 soniya oraliqda 60 marta urinadi);
   - `python manage.py migrate` — jadvallar va `CREATE EXTENSION IF NOT EXISTS vector`;
   - `python manage.py download_model` — modelni `hf_cache` volume'iga yuklaydi (birinchi marta ~470 MB) yoki keshdan tekshiradi; test embedding hisoblaydi.
3. `setup` muvaffaqiyatli tugagach `web` (Gunicorn) va `worker` (indekslash navbati) ishga tushadi.
4. Statik fayllar image yig'ilish vaqtida (`collectstatic`) tayyorlanadi va WhiteNoise orqali beriladi.
5. Production rejimida `web` `healthy` bo'lgach `caddy` ishga tushadi.

Holatni ko'rish:

```bash
make ps                            # web: healthy, worker: running, setup: exited (0)
make logs                          # web va worker loglari (make logs S=caddy)
curl http://localhost:8000/healthz/  # lokal rejimda: {"status": "ok"}
```

Birinchi ishga tushish internet tezligiga bog'liq: bazaviy image'lar, PyTorch (CPU, ~200 MB) va boshqa kutubxonalar, model (~470 MB) yuklanadi. Tayyor ilova image'i ~2.3 GB. Keyingi ishga tushishlar bir necha soniya davom etadi.

## 4. Modelni yuklash va keshlash

- Model Hugging Face'dan faqat bir marta yuklanadi va `hf_cache` nomli Docker volume'ida saqlanadi. Konteynerlar qayta yaratilsa yoki image yangilansa ham model qayta yuklanmaydi.
- Birinchi muvaffaqiyatli ishga tushishdan keyin `.env` da `HF_HUB_OFFLINE=1` qilib qo'ysangiz, ilova internetga umuman murojaat qilmaydi.
- Internet umuman yo'q server uchun: modelni internetli kompyuterda yuklab, volume'ga ko'chiring:

  ```bash
  # internetli mashinada
  docker compose run --rm setup            # model hf_cache volume'iga tushadi
  docker run --rm -v uzbek-semantic-search_hf_cache:/data -v "$PWD":/backup alpine \
      tar czf /backup/hf_cache.tgz -C /data .
  # oflayn serverda
  docker volume create uzbek-semantic-search_hf_cache
  docker run --rm -v uzbek-semantic-search_hf_cache:/data -v "$PWD":/backup alpine \
      tar xzf /backup/hf_cache.tgz -C /data
  ```

## 5. Hujjatlarni yuklash

- **Brauzer orqali:** "Hujjatlarim" sahifasi → PDF fayllarni tanlang → "Yuklash".
- **Serverdagi papkadan (ko'p fayl uchun qulay):**

  ```bash
  mkdir -p data/pdfs && cp /yo'l/hujjatlar/*.pdf data/pdfs/
  make import                        # yoki: make import PDF_DIR=/boshqa/papka
  # Makefile'siz:
  docker compose cp ./data/pdfs/. web:/tmp/pdfs
  docker compose exec web python manage.py import_pdfs /tmp/pdfs
  ```

  `import_pdfs` brauzer orqali yuklash bilan aynan bir xil tekshiruvlardan o'tkazadi.

Indekslash `worker` servisida bajariladi. Jadvaldagi holat avtomatik yangilanadi.

## 6. Sozlamalar

Barcha sozlamalar `.env` faylida (izohlari bilan: `.env.example`). Eng muhimlari:

| O'zgaruvchi | Standart | Izoh |
|---|---|---|
| `COMPOSE_FILE` | `docker-compose.yml` | Rejim: lokal yoki `docker-compose.yml:docker-compose.prod.yml` (Caddy). `make up`/`make prod` yozadi. |
| `DJANGO_SECRET_KEY` | — | Majburiy. `make` avtomatik yaratadi. |
| `DJANGO_ALLOWED_HOSTS` | `*` | Server domeni yoki IP manzili, masalan `search.example.uz,10.0.0.5`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | bo'sh | HTTPS ortida: `https://search.example.uz`. |
| `DJANGO_HTTPS` | `0` | HTTPS orqali berilsa `1` (Secure cookie). |
| `APP_BIND` / `APP_PORT` | `0.0.0.0` / `8000` | Lokal rejimdagi manzil va port (production'da ochilmaydi). `127.0.0.1` — faqat serverning o'zidan. |
| `SITE_ADDRESS` | `:80` | Production: `:80` (HTTP) yoki domen (avtomatik HTTPS). |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | Caddy portlari. Let's Encrypt uchun 80/443 bo'lishi shart. |
| `MAX_REQUEST_BODY` | `520MB` | Caddy qabul qiladigan eng katta so'rov. |
| `WEB_WORKERS` / `WEB_THREADS` | `1` / `4` | Har bir Gunicorn worker modelni alohida yuklaydi (o'lchangan: ~0.7–1.1 GB). |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | 384 o'lchamli boshqa model ham bo'lishi mumkin; almashtirgandan keyin hujjatlarni qayta indekslang. |
| `EMBEDDING_DEVICE` | `auto` | `cpu`, `cuda` yoki `auto`. |
| `CHUNK_MAX_TOKENS` / `CHUNK_OVERLAP_TOKENS` | `256` / `50` | Tajriba bilan tanlangan ([SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parchalarga-bolish)). O'zgartirilsa, mavjud hujjatlarni qayta indekslang. |
| `SEARCH_HIGHLIGHT_SENTENCES` | `1` | Eng mos gapni belgilash. `0` qilinsa, javob ~1.5 s dan ~30 ms gacha tezlashadi. |
| `MAX_UPLOAD_SIZE_MB` | `50` | Bitta fayl hajmi chegarasi. |
| `MAX_PDF_PAGES` | `1000` | Sahifalar soni chegarasi. |

Sozlamani o'zgartirgandan keyin: `make up` yoki `make prod` (konteynerlar yangi qiymatlar bilan qayta yaratiladi).

## 7. Boshqa reverse proxy (Nginx) ortida

Serverda allaqachon Nginx yoki boshqa proxy bo'lsa, lokal rejimni (`make up`) ishlating va proxy'ni `127.0.0.1:APP_PORT` ga yo'naltiring. Nginx misoli:

```nginx
server {
    server_name search.example.uz;
    client_max_body_size 520m;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}
```

`.env` da: `APP_BIND=127.0.0.1` (port faqat serverning o'zidan ochiq bo'ladi), `DJANGO_HTTPS=1`, `DJANGO_BEHIND_PROXY=1`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://search.example.uz`, `DJANGO_ALLOWED_HOSTS=search.example.uz`. Docker ochgan portlarni `ufw` kabi firewall'lar to'smaydi, shuning uchun `APP_BIND` muhim.

## 8. Doimiy saqlanadigan ma'lumotlar

| Volume | Ichida | Yo'qolsa |
|---|---|---|
| `pgdata` | PostgreSQL bazasi (hujjatlar, parchalar, vektorlar) | Barcha indekslar yo'qoladi |
| `media` | Yuklangan PDF fayllar | PDF'larni ochib bo'lmaydi, qayta indekslab bo'lmaydi |
| `hf_cache` | Embedding modeli | Keyingi ishga tushishda qayta yuklanadi |
| `caddy_data` | TLS sertifikatlari (production) | Caddy sertifikatni qayta oladi |

`make down` (`docker compose down`) volume'larni **o'chirmaydi**. `make clean` (`docker compose down -v`) esa barcha ma'lumotlarni o'chiradi: u tasdiq so'raydi, ehtiyot bo'ling.

## 9. Zaxira nusxa va tiklash

Zaxira nusxa:

```bash
make backup
# backups/db-YYYYMMDD-HHMMSS.dump        (pg_dump, custom format)
# backups/media-YYYYMMDD-HHMMSS.tar.gz   (yuklangan PDF'lar)
```

Muntazam zaxira uchun cron misoli (har kuni 03:00):

```cron
0 3 * * * cd /opt/uzbek-semantic-search && make backup >> backups/cron.log 2>&1
```

Tiklash (bo'sh o'rnatishga, fayl nomlarini o'zingiznikiga almashtiring):

```bash
docker compose up -d db
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' \
    < backups/db-YYYYMMDD-HHMMSS.dump
docker compose run --rm --no-deps -T --entrypoint "" web tar -xzf - -C /data \
    < backups/media-YYYYMMDD-HHMMSS.tar.gz
make up          # yoki make prod
```

Vektorlar ham bazada saqlangani uchun tiklangandan keyin qayta indekslash shart emas.

## 10. Yangilash

```bash
make update     # git pull --ff-only + qayta build; joriy rejim (lokal/production) saqlanadi
```

`setup` servisi yangi migratsiyalarni avtomatik qo'llaydi.

## 11. Testlarni serverda ishga tushirish

```bash
make test
# yoki
docker compose --profile test run --rm --build test
```

Testlar alohida `test_semantic_search` bazasini yaratadi va ishlab turgan ma'lumotlarga tegmaydi.

## 12. Muammolarni hal qilish

| Belgi | Sabab va yechim |
|---|---|
| `DJANGO_SECRET_KEY is not set` | `.env` fayli yo'q: `make init` (yoki `cp .env.example .env`). |
| `setup` `exited (1)`, logda `Cannot connect` / `huggingface.co` | Birinchi ishga tushishda modelni yuklash uchun internet yo'q. Internetni tekshiring yoki 4-bo'limdagi oflayn usuldan foydalaning. `docker compose logs setup`. |
| Brauzerda `Bad Request (400)` | Server manzili `DJANGO_ALLOWED_HOSTS` da yo'q. |
| Formani yuborganda `403 CSRF` | HTTPS ortida `DJANGO_CSRF_TRUSTED_ORIGINS` ni to'g'ri yozing. |
| Hujjat uzoq vaqt "Kutilmoqda" holatida | `worker` ishlamayapti: `docker compose ps`, `docker compose logs worker`. |
| Hujjat "Xatolik: skanerlangan" | PDF ichida matn qatlami yo'q. OCR qilingan nusxasini yuklang (`LIMITATIONS.md`). |
| Katta fayl yuklanmaydi (`413`) | Caddy'da `MAX_REQUEST_BODY`, Nginx'da `client_max_body_size` ni oshiring; `MAX_UPLOAD_SIZE_MB` ni tekshiring. |
| HTTPS sertifikat olinmayapti | `make logs S=caddy`. DNS serverga qaraganini va 80/443 portlar ochiqligini tekshiring. |
| `make prod` dan keyin `Bad Request (400)` | Saytga domen orqali kiring yoki `DJANGO_ALLOWED_HOSTS` ga IP manzilni qo'shing. |
| Konteyner `OOMKilled` | RAM yetmaydi: `WEB_WORKERS=1`, `EMBEDDING_BATCH_SIZE=8` qiling. |
| Port band | Lokal: `.env` da `APP_PORT`; production: `HTTP_PORT`/`HTTPS_PORT` (80/443 ni band qilgan boshqa servisni to'xtating). |
| `.env` yangidan yaratilgandan keyin baza ulanmaydi | `pgdata` volume eski parol bilan yaratilgan. Eski `POSTGRES_PASSWORD` ni qaytaring. |

Foydali buyruqlar:

```bash
make dbshell        # SQL konsol (psql)
make shell          # Django shell
make restart        # web va worker ni qayta ishga tushirish
make               # barcha buyruqlar ro'yxati
```
