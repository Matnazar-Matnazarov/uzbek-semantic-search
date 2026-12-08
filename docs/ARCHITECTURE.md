# Arxitektura

Bu hujjatda ilovaning tarkibiy qismlari, ma'lumotlar oqimi va hujjatning hayot sikli tasvirlangan.

## 1. Umumiy köriniş

Ilova bitta Django loyihasi. U Docker Compose orqali beşta servis körinişida işga tuşadi (production rejimida ularning oldida yana bitta servis — Caddy turadi):

```mermaid
flowchart LR
    U[Foydalanuvçi<br/>brauzer] -->|HTTP lokal rejimda| W[web<br/>Gunicorn + Django]
    U -.->|HTTPS production| C[caddy<br/>reverse proxy] -.-> W
    W -->|SQL| DB[(PostgreSQL 17<br/>+ pgvector)]
    W -->|PDF faylni yozadi| M[(media volume)]
    W -->|indekslaş vazifasi| R[(redis<br/>Celery broker)]
    R -->|vazifa| K[worker<br/>Celery]
    K -->|hujjatni egallaydi, vektorlarni yozadi| DB
    K -->|PDF faylni öqiydi| M
    W -. model .-> H[(hf_cache volume<br/>multilingual-e5-small)]
    K -. model .-> H
    S[setup<br/>bir martalik] -->|migratsiyalar| DB
    S -->|modelni yuklab oladi| H
```

| Servis | Vazifasi |
|---|---|
| `db` | PostgreSQL 17 va `vector` kengaytmasi (`pgvector/pgvector:pg17` image). Hujjatlar, matn parçalari va ularning vektorlari şu yerda saqlanadi. |
| `setup` | Har işga tuşişda bir marta bajariladi: bazani kutadi, migratsiyalarni qöllaydi (`CREATE EXTENSION vector` ham şu yerda), embedding modelini yuklab oladi yoki keşdan tekşiradi. Muvaffaqiyatli tugamagunça `web` va `worker` işga tuşmaydi. |
| `web` | Gunicorn ostidagi Django: interfeys, PDF yuklaş, öçiriş, qidiruv. Qidiruv sörovining embedding'ini hisoblaş uçun model şu jarayonda ham bir marta yuklanadi. |
| `redis` | Celery uçun xabar brokeri (`redis:7-alpine`). Faqat "N-hujjatni indeksla" xabarlarini taşiydi; taşqariga port oçilmaydi. AOF yoqilgan: navbat Redis qayta işga tuşganda ham saqlanadi. |
| `worker` | Celery worker (`celery -A config worker --pool=solo --concurrency=1`): vazifa kelgan hujjatdan matn ajratadi, parçalarga böladi, embedding hisoblaydi va pgvector'ga yozadi. |
| `caddy` | Faqat production rejimida (`docker-compose.prod.yml`, `make prod`): 80/443 portlarda sörovlarni qabul qiladi, HTTPS sertifikatini avtomatik oladi va sörovlarni `web:8000` ga uzatadi. Bu rejimda `web` porti taşqariga oçilmaydi. |

## 2. Kod tuzilmasi

```
config/                 Django sozlamalari, URL'lar, Gunicorn konfiguratsiyasi
apps/documents/         Hujjatlarni boşqariş
  models.py             Document, DocumentChunk
  forms.py              Bir neçta PDF yuklaş formasi
  selectors.py          Faqat öqiş uçun sörovlar (röyxat, statistika)
  views.py              Yupqa view'lar: faqat HTTP <-> servis
  services/
    upload.py           Fayl tekşiruvi (kengaytma, MIME, imzo, hajm, SHA-256), saqlaş
    pdf_extraction.py   PyMuPDF orqali sahifama-sahifa matn ajratiş
    indexing.py         Töliq indekslaş konveyeri, hujjatni egallaş, navbatni tiklaş
    indexing_queue.py   Commit'dan keyin Celery'ga vazifa yuboriş
    lifecycle.py        Öçiriş va qayta indekslaş
  tasks.py              Celery vazifasi va worker işga tuşgandagi tayyorgarlik
  management/commands/  download_model, import_pdfs
apps/search/            Semantik qidiruv
  services/
    text_normalization.py  Apostroflar; kirill va yangi alifbo -> klassik lotin
    chunking.py            Tokenizer asosidagi chunking
    embedding.py           multilingual-e5: ONNX Runtime + SentencePiece (lokal)
    semantic_search.py     Vektor qidiruv, natijalarni tartiblaş
    highlighting.py        Eng mos gapni belgilaş (oldindan saqlangan gap vektorlari)
  management/commands/  evaluate_search
templates/, static/     Özbek tilidagi interfeys (Django Templates + HTMX)
```

Biznes mantiq view'larda emas, `services/` modullarida joylaşgan. View'lar faqat sörovni qabul qiladi, servisni çaqiradi va şablonni qaytaradi. Şu sababli servislarni HTTP'siz, töğridan-töğri test qiliş mumkin.

## 3. Ma'lumotlar bazasi

```mermaid
erDiagram
    Document ||--o{ DocumentChunk : "chunks (ON DELETE CASCADE)"
    Document {
        bigint id PK
        varchar original_filename
        varchar file "documents/<uuid>.pdf"
        bigint file_size
        char sha256 UK "dublikatlarni aniqlaş"
        int page_count
        int pages_without_text
        int chunk_count
        varchar status "pending|extracting|indexing|ready|failed"
        smallint progress "0..100"
        text error_message
        varchar embedding_model "model@commit:onnx-fayl"
        timestamptz created_at
        timestamptz indexed_at
    }
    DocumentChunk {
        bigint id PK
        bigint document_id FK
        int page_number "PDF'dagi asl sahifa (1 dan)"
        int chunk_index "hujjat içidagi tartib"
        text text "foydalanuvçiga körsatiladigan asl matn"
        int token_count
        vector embedding "vector(384)"
        bytea sentence_embeddings "gap vektorlari, float16"
    }
```

- `sha256` ustunidagi `UNIQUE` çeklovi bir xil faylni ikki marta yuklaşga yöl qöymaydi (hatto bir vaqtda ikki sörov kelsa ham).
- `DocumentChunk.document` — `ON DELETE CASCADE`: hujjat öçirilsa, uning barça parçalari va vektorlari ham öçadi.
- `(document, chunk_index)` juftligi unikal; `(document, page_number)` böyiça indeks bor.
- Vektor ustuniga ANN (HNSW/IVFFlat) indeks qöyilmagan: bir neça ming parça uçun aniq (exact) qidiruv tezroq va heç qaçon mos natijani ötkazib yubormaydi. Sababi [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md) da.

## 4. Hujjatning hayot sikli

```mermaid
stateDiagram-v2
    [*] --> pending: PDF yuklandi (Kutilmoqda)
    pending --> extracting: worker navbatdan oldi (Matn ajratilmoqda)
    extracting --> indexing: matn va parçalar tayyor (Indekslanmoqda)
    extracting --> failed: matn yöq / PDF buzilgan (Xatolik)
    indexing --> ready: vektorlar saqlandi (Tayyor)
    indexing --> failed: kutilmagan xatolik
    ready --> pending: "Qayta indekslaş"
    failed --> pending: "Qayta indekslaş"
    ready --> [*]: Öçiriş
    failed --> [*]: Öçiriş
```

Holatlar interfeysda özbekça körsatiladi: *Kutilmoqda*, *Matn ajratilmoqda*, *Indekslanmoqda*, *Tayyor* (qidiruvga tayyor), *Xatolik*. Xatolik bölsa, sababi (masalan, «hujjat skanerlangan, OCR qöllab-quvvatlanmaydi») jadvalda körinadi.

## 5. Yuklaş oqimi

1. Foydalanuvçi bir yoki bir neçta PDF tanlaydi (bir martada 10 tagaça, har biri 50 MB gaça — sozlanadi).
2. `upload.validate_pdf()` har bir faylni tekşiradi:
   - kengaytma `.pdf`;
   - brauzer yuborgan MIME turi PDF turlaridan biri;
   - faylning birinçi 1024 baytida `%PDF-` imzosi bor (MIME'ga işonib qolmaslik uçun);
   - hajm çegarasi;
   - PyMuPDF faylni oça oladi, parol yöq, sahifalar soni 0 dan katta va çegaradan oşmaydi;
   - SHA-256 hisoblanadi va bazada şunday fayl bor-yöqligi tekşiriladi.
3. Fayl diskka tasodifiy nom bilan (`documents/<uuid>.pdf`) yoziladi — foydalanuvçi bergan nom diskda işlatilmaydi, şuning uçun path traversal imkonsiz. Asl nom faqat körsatiş uçun bazada saqlanadi.
4. `Document` yozuvi `pending` holatida yaratiladi. Agar yozuvni saqlaşda xato bölsa, fayl darhol öçiriladi (bazasiz fayl qolmaydi).
5. Sahifa yangilanadi; jadval HTMX orqali har 2 soniyada yangilanib turadi (faqat qayta işlanayotgan hujjat bölsa).

## 6. Indekslaş oqimi

```mermaid
sequenceDiagram
    participant W as web
    participant R as Redis
    participant Wk as worker (Celery)
    participant DB as PostgreSQL
    participant FS as media
    participant M as e5 modeli
    W->>DB: INSERT document (status = pending); COMMIT
    W->>R: index_document(id)  (on_commit)
    R->>Wk: vazifa
    Wk->>DB: UPDATE ... SET status = extracting WHERE id = N AND status = 'pending'
    Wk->>FS: PDF'ni öqiş
    Wk->>Wk: sahifalar matni, tozalaş, chunking, parçalar gaplari
    Wk->>DB: status = indexing
    loop har 16 ta matn (parçalar + takrorlanmas gaplar)
        Wk->>M: "passage: ..." embedding
        Wk->>DB: progress = N%
    end
    Wk->>DB: BEGIN; eski parçalarni öçiriş; yangilarini bulk INSERT; status = ready; COMMIT
```

- Redis faqat xabar taşiydi; hujjat holatining yagona manbai — `documents` jadvali. Vazifa hujjatni şartli `UPDATE` bilan egallaydi (`claim_document`): bitta hujjat uçun ikki xabar kelsa, faqat bittasi işlaydi, ikkinçisi `skipped` bilan tugaydi.
- Xabar `transaction.on_commit` dan keyin yuboriladi: worker hali bazaga yozilmagan qatorni heç qaçon olmaydi. Redis işlamasa yuklaş baribir muvaffaqiyatli bajariladi, hujjat `pending` qoladi.
- `acks_late`: xabar vazifa tugagaç tasdiqlanadi, worker hujjat örtasida öçsa xabar yöqolmaydi.
- Parçalar va vektorlar bitta tranzaksiyada almaştiriladi: qidiruv heç qaçon yarim indekslangan hujjatni körmaydi.
- Holat yangilanişlari `UPDATE ... WHERE id = ...` orqali bajariladi (`save()` emas). Şu sababli indekslaş paytida öçirilgan hujjat qayta "tirilib" qolmaydi; worker buni sezib, işni töxtatadi.
- Worker işga tuşganda (`worker_ready` signali, `tasks.prepare_worker`): modelni yuklaydi; `extracting`/`indexing` holatida qolib ketgan hujjatlarni (masalan, server öçib qolgan bölsa) `pending` ga qaytaradi; boşqa model bilan indekslangan `ready` hujjatlarni ham `pending` qiladi (`embedding_model` joriy `model_id` ga teng emas); söng barça `pending` hujjatlar uçun Redis'ga vazifa yuboradi. Şunday qilib, Redis'ga yetib bormagan yoki yöqolgan xabarlar ham tiklanadi.
- Xatolik hujjat darajasida uşlanadi: worker töxtamaydi, hujjat `failed` holatiga ötadi va sabab yoziladi.

## 7. Qidiruv oqimi

```mermaid
sequenceDiagram
    participant B as Brauzer
    participant V as search view
    participant S as semantic_search
    participant M as e5 modeli
    participant DB as PostgreSQL
    B->>V: GET /?q=iş haqi qanday hisoblanadi (HTMX)
    V->>S: semantic_search(q)
    S->>S: sörovni tekşiriş va normallaştiriş
    S->>M: "query: iş haqi qanday hisoblanadi"
    M-->>S: 384 ölçamli normallangan vektor (keşlanadi)
    S->>DB: ORDER BY embedding <=> :q LIMIT 60 (faqat status='ready')
    DB-->>S: nomzodlar (masofa böyiça tartiblangan)
    S->>S: bitta sahifaning takroriy parçalarini birlaştiriş, top 10
    S->>DB: 10 ta natijaning saqlangan gap vektorlari
    S->>S: gap vektorlari · q, eng mos gapni belgilaş (model çaqirilmaydi)
    S-->>V: natijalar + öxşaşlik foizi
    V-->>B: faqat natijalar bloki (HTML fragment)
```

Batafsil algoritm va öxşaşlik foizining matematikasi: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md).

## 8. Modelni yuklaş va resurslar

- Model ONNX Runtime'da işlaydi (PyTorch yöq), tokenlaş SentencePiece bilan. Bitta jarayon model bilan ~0.6 GB RAM oladi ([PERFORMANCE.md](PERFORMANCE.md)).
- Model har bir jarayonda **bir marta** (birinçi murojaatda, ip-xavfsiz tarzda) yuklanadi va keyin xotirada qoladi. `web` jarayonida Gunicorn worker'i işga tuşganda (`post_worker_init`) model oldindan yuklab qöyiladi, şuning uçun birinçi foydalanuvçi kutib qolmaydi.
- Model fayllari `hf_cache` volume'ida saqlanadi: internet faqat birinçi işga tuşişda kerak.
- Sörov embedding'lari LRU keşda (256 ta) saqlanadi: takroriy sörov modelga qayta murojaat qilmaydi.
- Qidiruvda model faqat sörov uçun çaqiriladi: natijalardagi gaplar vektorlari indekslaş vaqtida hisoblab qöyilgan.
- ONNX Runtime telemetriyasi öçirilgan (`ORT_DISABLE_TELEMETRY=1`): ilova özi taşqi serverlarga murojaat qilmaydi.

## 9. Xavfsizlik

- Barça özgartiruvçi amallar (yuklaş, öçiriş, qayta indekslaş) faqat `POST` va CSRF token bilan işlaydi; HTMX sörovlari ham `X-CSRFToken` sarlavhasini yuboradi.
- PDF fayllar `MEDIA_URL` orqali oçiq berilmaydi. Ular `/hujjatlar/<id>/pdf/` view'i orqali faqat bazadagi `id` böyiça qaytariladi — ixtiyoriy fayl yölini söraş imkoni yöq.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin` sarlavhalari yoqilgan; HTTPS ortida `DJANGO_HTTPS=1` bilan cookie'lar `Secure` böladi.
- Konteyner içida ilova root bölmagan `app` foydalanuvçisi nomidan işlaydi.
- Production rejimida Django faqat Caddy orqali oçiq: TLS, HTTP → HTTPS yönaltiriş va sörov hajmi çegarasi Caddy'da. `.env` fayli `make` tomonidan `600` huquqlari bilan yaratiladi, maxfiy kalit va baza paroli tasodifiy generatsiya qilinadi.
- Şablonlarda Django avtomatik escaping yoqilgan; PDF'dan olingan matn heç qaçon `safe` sifatida çiqarilmaydi.
