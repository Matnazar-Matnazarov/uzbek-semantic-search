# Arxitektura

Bu hujjatda ilovaning tarkibiy qismlari, ma'lumotlar oqimi va hujjatning hayot sikli tasvirlangan.

## 1. Umumiy ko'rinish

Ilova bitta Django loyihasi. U Docker Compose orqali to'rtta servis ko'rinishida ishga tushadi (production rejimida ularning oldida beshinchi servis — Caddy turadi):

```mermaid
flowchart LR
    U[Foydalanuvchi<br/>brauzer] -->|HTTP lokal rejimda| W[web<br/>Gunicorn + Django]
    U -.->|HTTPS production| C[caddy<br/>reverse proxy] -.-> W
    W -->|SQL| DB[(PostgreSQL 17<br/>+ pgvector)]
    W -->|PDF faylni yozadi| M[(media volume)]
    K[worker<br/>run_indexer] -->|navbatdan hujjat oladi| DB
    K -->|PDF faylni o'qiydi| M
    W -. model .-> H[(hf_cache volume<br/>multilingual-e5-small)]
    K -. model .-> H
    S[setup<br/>bir martalik] -->|migratsiyalar| DB
    S -->|modelni yuklab oladi| H
```

| Servis | Vazifasi |
|---|---|
| `db` | PostgreSQL 17 va `vector` kengaytmasi (`pgvector/pgvector:pg17` image). Hujjatlar, matn parchalari va ularning vektorlari shu yerda saqlanadi. |
| `setup` | Har ishga tushishda bir marta bajariladi: bazani kutadi, migratsiyalarni qo'llaydi (`CREATE EXTENSION vector` ham shu yerda), embedding modelini yuklab oladi yoki keshdan tekshiradi. Muvaffaqiyatli tugamaguncha `web` va `worker` ishga tushmaydi. |
| `web` | Gunicorn ostidagi Django: interfeys, PDF yuklash, o'chirish, qidiruv. Qidiruv so'rovining embedding'ini hisoblash uchun model shu jarayonda ham bir marta yuklanadi. |
| `worker` | `python manage.py run_indexer`: navbatdagi hujjatlardan matn ajratadi, parchalarga bo'ladi, embedding hisoblaydi va pgvector'ga yozadi. |
| `caddy` | Faqat production rejimida (`docker-compose.prod.yml`, `make prod`): 80/443 portlarda so'rovlarni qabul qiladi, HTTPS sertifikatini avtomatik oladi va so'rovlarni `web:8000` ga uzatadi. Bu rejimda `web` porti tashqariga ochilmaydi. |

## 2. Kod tuzilmasi

```
config/                 Django sozlamalari, URL'lar, Gunicorn konfiguratsiyasi
apps/documents/         Hujjatlarni boshqarish
  models.py             Document, DocumentChunk
  forms.py              Bir nechta PDF yuklash formasi
  selectors.py          Faqat o'qish uchun so'rovlar (ro'yxat, statistika)
  views.py              Yupqa view'lar: faqat HTTP <-> servis
  services/
    upload.py           Fayl tekshiruvi (kengaytma, MIME, imzo, hajm, SHA-256), saqlash
    pdf_extraction.py   PyMuPDF orqali sahifama-sahifa matn ajratish
    indexing.py         To'liq indekslash konveyeri va navbatdan hujjat olish
    lifecycle.py        O'chirish va qayta indekslash
  management/commands/  run_indexer, download_model, import_pdfs
apps/search/            Semantik qidiruv
  services/
    text_normalization.py  Apostroflarni birxillashtirish, kirill -> lotin
    chunking.py            Tokenizer asosidagi chunking
    embedding.py           multilingual-e5 bilan embedding (lokal)
    semantic_search.py     Vektor qidiruv, natijalarni tartiblash
    highlighting.py        Natija ichida eng mos gapni belgilash
  management/commands/  evaluate_search
templates/, static/     O'zbek tilidagi interfeys (Django Templates + HTMX)
```

Biznes mantiq view'larda emas, `services/` modullarida joylashgan. View'lar faqat so'rovni qabul qiladi, servisni chaqiradi va shablonni qaytaradi. Shu sababli servislarni HTTP'siz, to'g'ridan-to'g'ri test qilish mumkin.

## 3. Ma'lumotlar bazasi

```mermaid
erDiagram
    Document ||--o{ DocumentChunk : "chunks (ON DELETE CASCADE)"
    Document {
        bigint id PK
        varchar original_filename
        varchar file "documents/<uuid>.pdf"
        bigint file_size
        char sha256 UK "dublikatlarni aniqlash"
        int page_count
        int pages_without_text
        int chunk_count
        varchar status "pending|extracting|indexing|ready|failed"
        smallint progress "0..100"
        text error_message
        varchar embedding_model
        timestamptz created_at
        timestamptz indexed_at
    }
    DocumentChunk {
        bigint id PK
        bigint document_id FK
        int page_number "PDF'dagi asl sahifa (1 dan)"
        int chunk_index "hujjat ichidagi tartib"
        text text "foydalanuvchiga ko'rsatiladigan asl matn"
        int token_count
        vector embedding "vector(384)"
    }
```

- `sha256` ustunidagi `UNIQUE` cheklovi bir xil faylni ikki marta yuklashga yo'l qo'ymaydi (hatto bir vaqtda ikki so'rov kelsa ham).
- `DocumentChunk.document` — `ON DELETE CASCADE`: hujjat o'chirilsa, uning barcha parchalari va vektorlari ham o'chadi.
- `(document, chunk_index)` juftligi unikal; `(document, page_number)` bo'yicha indeks bor.
- Vektor ustuniga ANN (HNSW/IVFFlat) indeks qo'yilmagan: bir necha ming parcha uchun aniq (exact) qidiruv tezroq va hech qachon mos natijani o'tkazib yubormaydi. Sababi [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md) da.

## 4. Hujjatning hayot sikli

```mermaid
stateDiagram-v2
    [*] --> pending: PDF yuklandi (Kutilmoqda)
    pending --> extracting: worker navbatdan oldi (Matn ajratilmoqda)
    extracting --> indexing: matn va parchalar tayyor (Indekslanmoqda)
    extracting --> failed: matn yo'q / PDF buzilgan (Xatolik)
    indexing --> ready: vektorlar saqlandi (Tayyor)
    indexing --> failed: kutilmagan xatolik
    ready --> pending: "Qayta indekslash"
    failed --> pending: "Qayta indekslash"
    ready --> [*]: O'chirish
    failed --> [*]: O'chirish
```

Holatlar interfeysda o'zbekcha ko'rsatiladi: *Kutilmoqda*, *Matn ajratilmoqda*, *Indekslanmoqda*, *Tayyor* (qidiruvga tayyor), *Xatolik*. Xatolik bo'lsa, sababi (masalan, «hujjat skanerlangan, OCR qo'llab-quvvatlanmaydi») jadvalda ko'rinadi.

## 5. Yuklash oqimi

1. Foydalanuvchi bir yoki bir nechta PDF tanlaydi (bir martada 10 tagacha, har biri 50 MB gacha — sozlanadi).
2. `upload.validate_pdf()` har bir faylni tekshiradi:
   - kengaytma `.pdf`;
   - brauzer yuborgan MIME turi PDF turlaridan biri;
   - faylning birinchi 1024 baytida `%PDF-` imzosi bor (MIME'ga ishonib qolmaslik uchun);
   - hajm chegarasi;
   - PyMuPDF faylni ocha oladi, parol yo'q, sahifalar soni 0 dan katta va chegaradan oshmaydi;
   - SHA-256 hisoblanadi va bazada shunday fayl bor-yo'qligi tekshiriladi.
3. Fayl diskka tasodifiy nom bilan (`documents/<uuid>.pdf`) yoziladi — foydalanuvchi bergan nom diskda ishlatilmaydi, shuning uchun path traversal imkonsiz. Asl nom faqat ko'rsatish uchun bazada saqlanadi.
4. `Document` yozuvi `pending` holatida yaratiladi. Agar yozuvni saqlashda xato bo'lsa, fayl darhol o'chiriladi (bazasiz fayl qolmaydi).
5. Sahifa yangilanadi; jadval HTMX orqali har 2 soniyada yangilanib turadi (faqat qayta ishlanayotgan hujjat bo'lsa).

## 6. Indekslash oqimi

```mermaid
sequenceDiagram
    participant Wk as worker
    participant DB as PostgreSQL
    participant FS as media
    participant M as e5 modeli
    Wk->>DB: SELECT ... WHERE status='pending' FOR UPDATE SKIP LOCKED
    Wk->>DB: status = extracting
    Wk->>FS: PDF'ni o'qish
    Wk->>Wk: sahifalar matni, tozalash, chunking
    Wk->>DB: status = indexing
    loop har 16 ta parcha
        Wk->>M: "passage: ..." embedding
        Wk->>DB: progress = N%
    end
    Wk->>DB: BEGIN; eski parchalarni o'chirish; yangilarini bulk INSERT; status = ready; COMMIT
```

- Navbat alohida servis emas, `documents` jadvalining o'zi. `SELECT ... FOR UPDATE SKIP LOCKED` ikki worker bitta hujjatni olmasligini kafolatlaydi.
- Parchalar va vektorlar bitta tranzaksiyada almashtiriladi: qidiruv hech qachon yarim indekslangan hujjatni ko'rmaydi.
- Holat yangilanishlari `UPDATE ... WHERE id = ...` orqali bajariladi (`save()` emas). Shu sababli indekslash paytida o'chirilgan hujjat qayta "tirilib" qolmaydi; worker buni sezib, ishni to'xtatadi.
- Worker qayta ishga tushganda `extracting`/`indexing` holatida qolib ketgan hujjatlarni (masalan, server o'chib qolgan bo'lsa) yana `pending` ga qaytaradi.
- Xatolik hujjat darajasida ushlanadi: worker to'xtamaydi, hujjat `failed` holatiga o'tadi va sabab yoziladi.

## 7. Qidiruv oqimi

```mermaid
sequenceDiagram
    participant B as Brauzer
    participant V as search view
    participant S as semantic_search
    participant M as e5 modeli
    participant DB as PostgreSQL
    B->>V: GET /?q=ish haqi qanday hisoblanadi (HTMX)
    V->>S: semantic_search(q)
    S->>S: so'rovni tekshirish va normallashtirish
    S->>M: "query: ish haqi qanday hisoblanadi"
    M-->>S: 384 o'lchamli normallangan vektor (keshlanadi)
    S->>DB: ORDER BY embedding <=> :q LIMIT 60 (faqat status='ready')
    DB-->>S: nomzodlar (masofa bo'yicha tartiblangan)
    S->>S: bitta sahifaning takroriy parchalarini birlashtirish, top 10
    S->>M: natijalardagi gaplar embedding'i (eng mos gapni belgilash)
    S-->>V: natijalar + o'xshashlik foizi
    V-->>B: faqat natijalar bloki (HTML fragment)
```

Batafsil algoritm va o'xshashlik foizining matematikasi: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md).

## 8. Modelni yuklash va resurslar

- Model har bir jarayonda **bir marta** (birinchi murojaatda, ip-xavfsiz tarzda) yuklanadi va keyin xotirada qoladi. `web` jarayonida Gunicorn worker'i ishga tushganda (`post_worker_init`) model oldindan yuklab qo'yiladi, shuning uchun birinchi foydalanuvchi kutib qolmaydi.
- Model fayllari `hf_cache` volume'ida saqlanadi: internet faqat birinchi ishga tushishda kerak.
- So'rov embedding'lari LRU keshda (256 ta) saqlanadi: takroriy so'rov modelga qayta murojaat qilmaydi.

## 9. Xavfsizlik

- Barcha o'zgartiruvchi amallar (yuklash, o'chirish, qayta indekslash) faqat `POST` va CSRF token bilan ishlaydi; HTMX so'rovlari ham `X-CSRFToken` sarlavhasini yuboradi.
- PDF fayllar `MEDIA_URL` orqali ochiq berilmaydi. Ular `/hujjatlar/<id>/pdf/` view'i orqali faqat bazadagi `id` bo'yicha qaytariladi — ixtiyoriy fayl yo'lini so'rash imkoni yo'q.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin` sarlavhalari yoqilgan; HTTPS ortida `DJANGO_HTTPS=1` bilan cookie'lar `Secure` bo'ladi.
- Konteyner ichida ilova root bo'lmagan `app` foydalanuvchisi nomidan ishlaydi.
- Production rejimida Django faqat Caddy orqali ochiq: TLS, HTTP → HTTPS yo'naltirish va so'rov hajmi chegarasi Caddy'da. `.env` fayli `make` tomonidan `600` huquqlari bilan yaratiladi, maxfiy kalit va baza paroli tasodifiy generatsiya qilinadi.
- Shablonlarda Django avtomatik escaping yoqilgan; PDF'dan olingan matn hech qachon `safe` sifatida chiqarilmaydi.
