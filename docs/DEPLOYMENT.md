# Serverga örnatiş (deployment)

Bu yöriqnoma Linux serverda ilovani noldan işga tuşiriş, sozlaş, zaxira nusxa oliş va muammolarni hal qiliş uçun.

## 1. Talablar

| Resurs | Minimal | Tavsiya |
|---|---|---|
| OS | Docker işlaydigan istalgan 64-bit Linux (Ubuntu 22.04+, Debian 12+, RHEL 9+) | — |
| Docker | Docker Engine 24+ va Docker Compose v2.24+ (`docker compose` buyruği) | eng sönggi barqaror versiya |
| CPU | 2 yadro | 4+ yadro (indekslaş tezroq) |
| RAM | 2 GB böş (web ~0.6 GB, worker indekslaş paytida ~1.05 GB gaça, PostgreSQL, Redis ~10 MB) | 4+ GB |
| Disk | 3 GB böş (ilova image'i ~0.7 GB, PostgreSQL va Caddy image'lari, model ~0.5 GB, PDF va baza) | 10+ GB |
| Internet | faqat birinçi işga tuşişda (image'lar va model yuklanadi) | — |

Docker va `make` örnatilmagan bölsa (Ubuntu/Debian misolida):

```bash
sudo apt install -y make git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # keyin tizimdan çiqib qayta kiring
docker compose version            # v2.24 yoki undan yuqori bölişi kerak
```

Python, PostgreSQL, pgvector yoki boşqa kutubxonalarni qölda örnatiş **şart emas** — hammasi konteynerlar içida.

## 2. Örnatiş

### 2.1. Lokal yoki içki tarmoqda (bitta buyruq)

```bash
git clone https://github.com/Matnazar-Matnazarov/uzbek-semantic-search.git
cd uzbek-semantic-search
make up
```

`make up`:
1. `.env` yöq bölsa, uni `.env.example` dan yaratadi (huquqlari `600`) va `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` ga tasodifiy qiymat yozadi. Mavjud `.env` dagi qiymatlar özgartirilmaydi, faqat `change-me...` körinişidagi namunaviy qiymatlar almaştiriladi;
2. `.env` ga `COMPOSE_FILE=docker-compose.yml` (lokal rejim) yozadi;
3. `docker compose up -d --build --remove-orphans` ni bajaradi;
4. `web` konteyneri `healthy` bölgunça kutadi va manzilni çiqaradi.

Brauzerda: `http://<server-ip>:8000/` (port `.env` dagi `APP_PORT` orqali özgaradi).

### 2.2. Production: Caddy va avtomatik HTTPS

Şartlar: domenning DNS `A` (va/yoki `AAAA`) yozuvi serverga qaragan, 80 va 443 portlar internetdan oçiq.

```bash
make prod DOMAIN=search.example.uz
```

`make prod` `.env` ga quyidagilarni yozadi va ilovani Caddy orqasida işga tuşiradi:

| Özgaruvçi | Qiymat |
|---|---|
| `COMPOSE_FILE` | `docker-compose.yml:docker-compose.prod.yml` |
| `SITE_ADDRESS` | `search.example.uz` |
| `DJANGO_ALLOWED_HOSTS` | `search.example.uz` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://search.example.uz` |
| `DJANGO_HTTPS` | `1` (CSRF va xabar cookie'lari faqat HTTPS orqali) |

`docker-compose.prod.yml` asosiy faylga qöşimça qatlam:
- `caddy` servisi (`caddy:2-alpine`) 80/443 portlarni egallaydi va [deploy/Caddyfile](../deploy/Caddyfile) böyiça sörovlarni `web:8000` ga uzatadi. Sertifikat va kalitlar `caddy_data` volume'ida saqlanadi;
- `web` servisining porti taşqariga **oçilmaydi** (`ports: !reset []`), ilovaga faqat Caddy orqali kiriladi;
- `web` ga `DJANGO_BEHIND_PROXY=1` beriladi: Django HTTPS sörovni Caddy yuborgan `X-Forwarded-Proto` sarlavhasi orqali taniydi;
- Caddy `web` konteyneri `healthy` bölgandan keyingina işga tuşadi.

Caddy HTTP'ni HTTPS'ga avtomatik yönaltiradi, javoblarni `zstd`/`gzip` bilan siqadi, `Server` sarlavhasini olib taşlaydi va sörov hajmini `MAX_REQUEST_BODY` (standart `520MB` = 10 ta × 50 MB + zaxira) bilan çeklaydi.

Domen bölmasa (masalan, içki tarmoqda IP orqali): `make prod`. Bunda `SITE_ADDRESS=:80` böladi va Caddy oddiy HTTP beradi. Keyinroq domen qöşiş: `make prod DOMAIN=...`.

Tanlangan rejim `.env` dagi `COMPOSE_FILE` da saqlanadi, şuning uçun keyingi `make logs`, `make backup` yoki oddiy `docker compose ps` ham şu rejimda işlaydi. Lokal rejimga qaytiş: `make up` (Caddy konteyneri öçiriladi).

### 2.3. Make'siz

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # DJANGO_SECRET_KEY uçun
# .env da DJANGO_SECRET_KEY va POSTGRES_PASSWORD ni özgartiring
docker compose up -d --build
# production: .env da COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml,
# SITE_ADDRESS, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS, DJANGO_HTTPS=1
```

## 3. Işga tuşiş jarayonida nima böladi

1. `db` (PostgreSQL 17 + pgvector) işga tuşadi; `healthcheck` (`pg_isready`) muvaffaqiyatli bölmagunça boşqa servislar kutadi.
2. `setup` servisi:
   - bazaga ulanişni kutadi (qöşimça himoya, 2 soniya oraliqda 60 marta urinadi);
   - `python manage.py migrate` — jadvallar va `CREATE EXTENSION IF NOT EXISTS vector`;
   - `python manage.py download_model` — model fayllarini (`onnx/model.onnx` ~470 MB va `sentencepiece.bpe.model` ~5 MB) `hf_cache` volume'iga yuklaydi yoki keşdan tekşiradi; test embedding hisoblaydi.
3. `redis` (Celery brokeri) `healthy` bölgaç va `setup` muvaffaqiyatli tugagaç `web` (Gunicorn) va `worker` (Celery) işga tuşadi.
4. Statik fayllar image yiğiliş vaqtida (`collectstatic`) tayyorlanadi va WhiteNoise orqali beriladi.
5. Production rejimida `web` `healthy` bölgaç `caddy` işga tuşadi.

Holatni köriş:

```bash
make ps                            # web: healthy, worker: running, setup: exited (0)
make logs                          # web va worker loglari (make logs S=caddy)
curl http://localhost:8000/healthz/  # lokal rejimda: {"status": "ok"}
```

Birinçi işga tuşiş internet tezligiga boğliq: bazaviy image'lar, Python kutubxonalari (ONNX Runtime va boşqalar, ~100 MB) va model (~470 MB) yuklanadi. Tayyor ilova image'i ~0.7 GB. Keyingi işga tuşişlar bir neça soniya davom etadi.

## 4. Modelni yuklaş va keşlaş

- Model Hugging Face'dan faqat bir marta yuklanadi va `hf_cache` nomli Docker volume'ida saqlanadi. Konteynerlar qayta yaratilsa yoki image yangilansa ham model qayta yuklanmaydi.
- Birinçi muvaffaqiyatli işga tuşişdan keyin `.env` da `HF_HUB_OFFLINE=1` qilib qöysangiz, ilova internetga umuman murojaat qilmaydi.
- Internet umuman yöq server uçun: modelni internetli kompyuterda yuklab, volume'ga köçiring:

  ```bash
  # internetli maşinada
  docker compose run --rm setup            # model hf_cache volume'iga tuşadi
  docker run --rm -v uzbek-semantic-search_hf_cache:/data -v "$PWD":/backup alpine \
      tar czf /backup/hf_cache.tgz -C /data .
  # oflayn serverda
  docker volume create uzbek-semantic-search_hf_cache
  docker run --rm -v uzbek-semantic-search_hf_cache:/data -v "$PWD":/backup alpine \
      tar xzf /backup/hf_cache.tgz -C /data
  ```

## 5. Hujjatlarni yuklaş

- **Brauzer orqali:** "Hujjatlarim" sahifasi → PDF fayllarni tanlang → "Yuklaş".
- **Serverdagi papkadan (köp fayl uçun qulay):**

  ```bash
  mkdir -p data/pdfs && cp /yo'l/hujjatlar/*.pdf data/pdfs/
  make import                        # yoki: make import PDF_DIR=/boşqa/papka
  # Makefile'siz:
  docker compose cp ./data/pdfs/. web:/tmp/pdfs
  docker compose exec web python manage.py import_pdfs /tmp/pdfs
  ```

  `import_pdfs` brauzer orqali yuklaş bilan aynan bir xil tekşiruvlardan ötkazadi.

Indekslaş `worker` servisida bajariladi. Jadvaldagi holat avtomatik yangilanadi.

## 6. Sozlamalar

Barça sozlamalar `.env` faylida (izohlari bilan: `.env.example`). Eng muhimlari:

| Özgaruvçi | Standart | Izoh |
|---|---|---|
| `COMPOSE_FILE` | `docker-compose.yml` | Rejim: lokal yoki `docker-compose.yml:docker-compose.prod.yml` (Caddy). `make up`/`make prod` yozadi. |
| `DJANGO_SECRET_KEY` | — | Majburiy. `make` avtomatik yaratadi. |
| `DJANGO_ALLOWED_HOSTS` | `*` | Server domeni yoki IP manzili, masalan `search.example.uz,10.0.0.5`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | böş | HTTPS ortida: `https://search.example.uz`. |
| `DJANGO_HTTPS` | `0` | HTTPS orqali berilsa `1` (Secure cookie). |
| `APP_BIND` / `APP_PORT` | `0.0.0.0` / `8000` | Lokal rejimdagi manzil va port (production'da oçilmaydi). `127.0.0.1` — faqat serverning özidan. |
| `SITE_ADDRESS` | `:80` | Production: `:80` (HTTP) yoki domen (avtomatik HTTPS). |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | Caddy portlari. Let's Encrypt uçun 80/443 bölişi şart. |
| `MAX_REQUEST_BODY` | `520MB` | Caddy qabul qiladigan eng katta sörov. |
| `WEB_WORKERS` / `WEB_THREADS` | `1` / `4` | Har bir Gunicorn worker modelni alohida yuklaydi (ölçangan: ~0.6 GB). Thread'lar bitta modelni bölişadi. |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | XLM-RoBERTa tokenizatorli, 384 ölçamli, ONNX nusxasi bor model. Almaştirilsa, hujjatlar avtomatik qayta indekslanadi. |
| `EMBEDDING_ONNX_FILE` | `onnx/model.onnx` | `onnx/model_qint8_avx512_vnni.onnx` — int8: xotira ~2 barobar kam, indekslaş tezroq, lekin qidiruv sifati past ([PERFORMANCE.md](PERFORMANCE.md)). Almaştirilsa, hujjatlar avtomatik qayta indekslanadi. |
| `EMBEDDING_THREADS` | `0` | Bitta jarayonda model işlatadigan CPU oqimlari; `0` — barça yadrolar. Serverda boşqa oğir servislar bölsa kamaytiring. |
| `CHUNK_MAX_TOKENS` / `CHUNK_OVERLAP_TOKENS` | `256` / `50` | Tajriba bilan tanlangan ([SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parçalarga-böliş)). Özgartirilsa, mavjud hujjatlarni qayta indekslang. |
| `SEARCH_HIGHLIGHT_SENTENCES` | `1` | Natijada eng mos gapni belgilaş. Gap vektorlari indekslaşda hisoblanadi, şuning uçun qidiruvni sekinlaştirmaydi; `0` qilinsa, indekslaş tezlaşadi, lekin belgilaş bölmaydi. |
| `MAX_UPLOAD_SIZE_MB` | `50` | Bitta fayl hajmi çegarasi. |
| `MAX_PDF_PAGES` | `1000` | Sahifalar soni çegarasi. |

Sozlamani özgartirgandan keyin: `make up` yoki `make prod` (konteynerlar yangi qiymatlar bilan qayta yaratiladi).

## 7. Boşqa reverse proxy (Nginx) ortida

Serverda allaqaçon Nginx yoki boşqa proxy bölsa, lokal rejimni (`make up`) işlating va proxy'ni `127.0.0.1:APP_PORT` ga yönaltiring. Nginx misoli:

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

`.env` da: `APP_BIND=127.0.0.1` (port faqat serverning özidan oçiq böladi), `DJANGO_HTTPS=1`, `DJANGO_BEHIND_PROXY=1`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://search.example.uz`, `DJANGO_ALLOWED_HOSTS=search.example.uz`. Docker oçgan portlarni `ufw` kabi firewall'lar tösmaydi, şuning uçun `APP_BIND` muhim.

## 8. Doimiy saqlanadigan ma'lumotlar

| Volume | Içida | Yöqolsa |
|---|---|---|
| `pgdata` | PostgreSQL bazasi (hujjatlar, parçalar, vektorlar) | Barça indekslar yöqoladi |
| `media` | Yuklangan PDF fayllar | PDF'larni oçib bölmaydi, qayta indekslab bölmaydi |
| `hf_cache` | Embedding modeli | Keyingi işga tuşişda qayta yuklanadi |
| `caddy_data` | TLS sertifikatlari (production) | Caddy sertifikatni qayta oladi |

`make down` (`docker compose down`) volume'larni **öçirmaydi**. `make clean` (`docker compose down -v`) esa barça ma'lumotlarni öçiradi: u tasdiq söraydi, ehtiyot böling.

## 9. Zaxira nusxa va tiklaş

Zaxira nusxa:

```bash
make backup
# backups/db-YYYYMMDD-HHMMSS.dump        (pg_dump, custom format)
# backups/media-YYYYMMDD-HHMMSS.tar.gz   (yuklangan PDF'lar)
```

Muntazam zaxira uçun cron misoli (har kuni 03:00):

```cron
0 3 * * * cd /opt/uzbek-semantic-search && make backup >> backups/cron.log 2>&1
```

Tiklaş (böş örnatişga, fayl nomlarini özingiznikiga almaştiring):

```bash
docker compose up -d db
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' \
    < backups/db-YYYYMMDD-HHMMSS.dump
docker compose run --rm --no-deps -T --entrypoint "" web tar -xzf - -C /data \
    < backups/media-YYYYMMDD-HHMMSS.tar.gz
make up          # yoki make prod
```

Vektorlar ham bazada saqlangani uçun tiklangandan keyin qayta indekslaş şart emas.

## 10. Yangilaş

```bash
make update     # git pull --ff-only + qayta build; joriy rejim (lokal/production) saqlanadi
```

`setup` servisi yangi migratsiyalarni avtomatik qöllaydi.

## 11. Testlarni serverda işga tuşiriş

```bash
make test
# yoki
docker compose --profile test run --rm --build test
```

Testlar alohida `test_semantic_search` bazasini yaratadi va işlab turgan ma'lumotlarga tegmaydi.

## 12. Muammolarni hal qiliş

| Belgi | Sabab va yeçim |
|---|---|
| `DJANGO_SECRET_KEY is not set` | `.env` fayli yöq: `make init` (yoki `cp .env.example .env`). |
| `setup` `exited (1)`, logda `Cannot connect` / `huggingface.co` | Birinçi işga tuşişda modelni yuklaş uçun internet yöq. Internetni tekşiring yoki 4-bölimdagi oflayn usuldan foydalaning. `docker compose logs setup`. |
| Brauzerda `Bad Request (400)` | Server manzili `DJANGO_ALLOWED_HOSTS` da yöq. |
| Formani yuborganda `403 CSRF` | HTTPS ortida `DJANGO_CSRF_TRUSTED_ORIGINS` ni töğri yozing. |
| Hujjat uzoq vaqt "Kutilmoqda" holatida | `worker` yoki `redis` işlamayapti: `docker compose ps`, `docker compose logs worker redis`. Ikkalasi işlab turgan bölsa `docker compose restart worker`: worker işga tuşganda barça kutilayotgan hujjatlarni navbatga qayta qöyadi. |
| Hujjat "Xatolik: Kutilmagan xatolik (OperationalError)" | Indekslaş paytida baza xatosi, köpinça disk tölgan (`df -h`, `docker system df`). Joy böşatib, hujjatni "Qayta indekslaş" qiling. |
| Hujjat "Xatolik: skanerlangan" | PDF içida matn qatlami yöq. OCR qilingan nusxasini yuklang (`LIMITATIONS.md`). |
| Katta fayl yuklanmaydi (`413`) | Caddy'da `MAX_REQUEST_BODY`, Nginx'da `client_max_body_size` ni oşiring; `MAX_UPLOAD_SIZE_MB` ni tekşiring. |
| HTTPS sertifikat olinmayapti | `make logs S=caddy`. DNS serverga qaraganini va 80/443 portlar oçiqligini tekşiring. |
| `make prod` dan keyin `Bad Request (400)` | Saytga domen orqali kiring yoki `DJANGO_ALLOWED_HOSTS` ga IP manzilni qöşing. |
| Konteyner `OOMKilled` | RAM yetmaydi: `WEB_WORKERS=1`, `EMBEDDING_BATCH_SIZE=8` qiling; yana kerak bölsa int8 model (`EMBEDDING_ONNX_FILE=onnx/model_qint8_avx512_vnni.onnx`). |
| Port band | Lokal: `.env` da `APP_PORT`; production: `HTTP_PORT`/`HTTPS_PORT` (80/443 ni band qilgan boşqa servisni töxtating). |
| `.env` yangidan yaratilgandan keyin baza ulanmaydi | `pgdata` volume eski parol bilan yaratilgan. Eski `POSTGRES_PASSWORD` ni qaytaring. |

Foydali buyruqlar:

```bash
make dbshell        # SQL konsol (psql)
make shell          # Django shell
make restart        # web va worker ni qayta işga tuşiriş
make               # barça buyruqlar röyxati
```
