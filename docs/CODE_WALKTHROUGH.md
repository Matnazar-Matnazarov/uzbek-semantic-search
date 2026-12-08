# Kod qanday işlaydi

Bu hujjat loyiha kodini öqişni boşlayotgan dasturçi uçun: qaysi fayl nima qiladi, sörov va hujjat kod içida qaysi yöldan ötadi va qaysi joyni özgartiriş kerak bölsa, qayerdan boşlaş kerak. Algoritmlarning matematik tafsilotlari [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md) da, qarorlarning sabablari [TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md) va [FAQ.md](FAQ.md) da.

## 1. Loyiha tuzilmasi

```
config/                      Django loyihasi: sozlamalar, URL'lar, WSGI, Gunicorn
  settings.py                barça sozlamalar .env dagi özgaruvçilardan öqiladi
  urls.py                    "/" -> qidiruv, "/hujjatlar/" -> hujjatlar, "/healthz/"
  gunicorn.conf.py           worker işga tuşganda modelni oldindan yuklaydi
apps/
  documents/                 hujjatlar: yuklaş, saqlaş, indekslaş navbati
    models.py                Document va DocumentChunk jadvallari
    migrations/              jadvallar sxemasi (0001: pgvector kengaytmasi + jadvallar)
    forms.py                 bir neçta PDF tanlaş maydoni
    views.py                 sahifa, jadval (HTMX), öçiriş, qayta indekslaş, PDF beriş
    selectors.py             faqat öqiydigan sörovlar (röyxat, statistika)
    services/                biznes mantiq (view'lardan ajratilgan)
      upload.py              PDF tekşiruvi va saqlaş
      pdf_extraction.py      PyMuPDF bilan sahifama-sahifa matn ajratiş va tozalaş
      indexing.py            indekslaş konveyeri, hujjatni egallaş, navbatni tiklaş
      indexing_queue.py      commit'dan keyin Celery'ga vazifa yuboriş
      lifecycle.py           öçiriş va qayta indekslaş
    tasks.py                 Celery vazifasi (index_document_task) va worker_ready signali
    management/commands/     import_pdfs, download_model
    tests/
  search/                    qidiruv
    views.py                 qidiruv sahifasi va HTMX natijalar bloki
    services/
      text_normalization.py  apostroflar, kirill/yangi alifbo -> klassik lotin, eski şriftlar
      chunking.py            gaplarga va ~256 tokenlik parçalarga böliş
      embedding.py           ONNX Runtime orqali multilingual-e5 modeli
      highlighting.py        eng mos gapni belgilaş (oldindan hisoblangan vektorlar bilan)
      semantic_search.py     sörov -> vektor -> pgvector -> top 10
    management/commands/     evaluate_search (sifatni ölçaş)
    tests/
templates/                   Django şablonlari (HTMX bilan)
static/                      CSS, HTMX va kiçik JS
tests/                       haqiqiy model bilan integratsiya testlari
conftest.py                  umumiy pytest fixture'lari (soxta embedding modeli, test PDF'lar)
deploy/Caddyfile             production'dagi reverse proxy
scripts/                     konteyner entrypoint'i, .env sozlaş, kutiş skriptlari
docs/                        hujjatlar va baholaş ma'lumotlari
```

### Ikkita Django ilovasi (app) nima uçun?

`documents` — "hujjat bilan nima sodir böladi" (yuklaş, saqlaş, holatlar, navbat). `search` — "matn bilan nima qilinadi" (normallaştiriş, böliş, vektorlaş, qidiriş). `search` ilovasining `services/` modullari Django modellariga deyarli boğliq emas (faqat `semantic_search.py` bazaga murojaat qiladi), şuning uçun ularni alohida test qiliş oson. `documents.services.indexing` esa `search.services` dagi chunking va embedding'ni işlatadi: boğliqlik bir tomonlama.

Ilovalar `apps/` papkasida turadi va `INSTALLED_APPS` da `apps.documents`, `apps.search` deb röyxatdan ötgan (har birining `apps.py` faylida `name = "apps.documents"`).

### "Services" qatlami

View'lar ingiçka: sörovni öqiydi, service funksiyasini çaqiradi va şablonni qaytaradi. Barça mantiq `services/` da. Sabab: bir xil mantiqni view ham, management buyruği ham (`import_pdfs` va `upload.create_document`), worker ham işlatadi va uni HTTP'siz test qiliş mumkin.

## 2. Ma'lumotlar modeli

`apps/documents/models.py`:

**`Document`** — bitta yuklangan PDF.

| Maydon | Vazifasi |
|---|---|
| `original_filename` | Foydalanuvçiga körsatiladigan nom (diskda tasodifiy UUID nom işlatiladi) |
| `file` | `documents/<uuid>.pdf` |
| `sha256` (unique) | Dublikatni aniqlaş |
| `page_count`, `pages_without_text`, `chunk_count` | Statistika |
| `status`, `progress`, `error_message` | Hayot sikli: `pending → extracting → indexing → ready` yoki `failed` |
| `embedding_model` | Vektorlar qaysi model bilan hisoblangani (`EmbeddingService.model_id`). Model almaşsa, hujjat avtomatik qayta indekslanadi |

**`DocumentChunk`** — bitta sahifaning bir parçasi.

| Maydon | Vazifasi |
|---|---|
| `document` (FK, `CASCADE`) | Hujjat öçirilsa, parçalar ham öçadi |
| `page_number` | PDF'dagi jismoniy sahifa (1 dan) |
| `chunk_index` | Hujjat içidagi tartib raqami |
| `text` | Ekranda körsatiladigan asl matn |
| `embedding` | `vector(384)` — pgvector ustuni, qidiruv şu böyiça |
| `sentence_embeddings` | Parça gaplarining vektorlari (`float16` baytlar) — eng mos gapni belgilaş uçun |

Migratsiyalar: `0001_initial` avval `VectorExtension()` (`CREATE EXTENSION IF NOT EXISTS vector`) ni bajaradi, keyin jadvallarni yaratadi. `0002_chunk_sentence_embeddings` gap vektorlari ustunini qöşadi.

## 3. Hujjat yuklanganda nima böladi

```
brauzer POST /hujjatlar/ (multipart, bir neçta fayl)
  -> documents.views.document_list
     -> DocumentUploadForm (fayllar soni çegarasi)
     -> har bir fayl uçun services.upload.create_document(uploaded)
          validate_pdf: kengaytma, böş emasligi, hajm, MIME, "%PDF-" imzosi,
                        PyMuPDF bilan oçilişi, parol yöqligi, sahifalar soni
          sha256 -> dublikat bölsa DuplicateDocumentError
          fayl diskka (tasodifiy nom), keyin Document(status="pending") — bitta tranzaksiyada
     -> natija messages orqali, keyin redirect (POST/Redirect/GET)
```

Indekslaş bu sörov içida **bajarilmaydi**: sörov darhol javob qaytaradi, hujjat esa navbatda turadi.

## 4. Indekslaş (worker)

Docker'dagi `worker` servisi Celery worker'ini işga tuşiradi: `celery -A config worker --pool=solo --concurrency=1`. Celery ilovasi `config/celery.py` da, sozlamalar `config/settings.py` dagi `CELERY_*` qiymatlarda.

Vazifa qanday yuboriladi: `create_document` va `request_reindex` hujjatni `pending` qilgaç `enqueue_indexing(id)` ni çaqiradi. U `transaction.on_commit` orqali, tranzaksiya yakunlangandan keyingina `index_document_task.delay(id)` yuboradi. Redis işlamasa xato logga yoziladi, hujjat esa `pending` qoladi.

```
tasks.prepare_worker                    # worker_ready signali, worker işga tuşganda bir marta
  embedder.warmup()                     # modelni yuklaş (birinçi marta yuklab oliş)
  requeue_interrupted_documents()       # oldingi worker yiqilgan bölsa, çala hujjatlar -> pending
  requeue_outdated_documents(model_id)  # boşqa model bilan indekslangan hujjatlar -> pending
  enqueue_pending_documents()           # barça pending hujjatlar uçun Redis'ga vazifa

tasks.index_document_task(id)           # Redis'dan kelgan har bir xabar
  claim_document(id)                    # UPDATE ... WHERE status='pending' -> extracting; yutqazsa "skipped"
  index_document(id)
  release_memory()                      # gc + malloc_trim: katta hujjatdan keyin xotirani OS'ga qaytaradi
```

`--pool=solo --concurrency=1`: bitta jarayon, bir vaqtda bitta hujjat. ONNX Runtime bitta hujjatda barça yadrolarni işlatadi, ikkinçi jarayon faqat xotirani ikki barobar qiladi.

`services/indexing.py :: index_document`:

1. `pdf_extraction.extract_pages(path)` — sahifalar matni (sarlavha/pastki yozuv, sahifa raqami, mundarija nuqtalari, öqib bölmaydigan bloklar olib taşlangan).
2. `TextChunker.split_pages` — har sahifa gaplar çegarasida ~256 tokenlik parçalarga (50 token overlap).
3. `_sentence_plan` — har parçaning gaplari va hujjatdagi **takrorlanmas** gaplar röyxati (overlap tufayli bir gap ikki parçada bölişi mumkin — u bir marta hisoblanadi).
4. `embedder.embed_passages(parchalar + gaplar, progress)` — bitta ötişda barça vektorlar; har batch'dan keyin `progress` yangilanadi (interfeysdagi foiz).
5. Bitta tranzaksiyada: hujjat qatori `SELECT ... FOR UPDATE` bilan qulflanadi, eski parçalar öçiriladi, yangilari `bulk_create` bilan yoziladi, status `ready` böladi.

Xatolar: `PdfExtractionError` (foydalanuvçiga tuşunarli xabar) va boşqa istisnolar hujjatni `failed` holatiga ötkazadi — worker yiqilmaydi. Hujjat indekslaş paytida öçirilsa, `_update` 0 qatorni yangilaydi va `DocumentDeletedError` kötariladi: öçirilgan hujjat heç qaçon qayta "tirilmaydi" (`save()` örniga `filter().update()` aynan şuning uçun).

## 5. Qidiruv

```
brauzer GET /?q=...  (HTMX: HX-Request sarlavhasi bilan)
  -> search.views.search
     -> services.semantic_search.semantic_search(q)
          clean_query: 2..500 belgi, kamida bitta harf/raqam
          embedder.embed_query(q)            # "query: " + normallaştirilgan matn -> 384 vektor (LRU keş)
          SQL: ORDER BY embedding <=> q LIMIT 60   (faqat status = ready hujjatlar)
          takrorlarni olib taşlaş: bitta (hujjat, sahifa) dan bitta, bir xil matndan bitta
          top 10
          _with_highlights: 10 ta parçaning gap vektorlari bitta sörov bilan olinadi,
                            har biri uçun vektorlar @ q -> eng katta ball -> <mark>
     -> HTMX bölsa search/_results.html (faqat natijalar bloki), aks holda butun sahifa
```

Qidiruv vaqtida model faqat **bitta marta** — sörovning özi uçun çaqiriladi. Gaplarni belgilaş oldindan saqlangan vektorlar bilan bajariladi.

## 6. Matn normallaştiriş: bitta funksiya, ikki joy

`text_normalization.prepare_for_embedding(text)` parça ham, sörov ham modelga berilişidan oldin çaqiriladi (`EmbeddingService.prepare`). Şu sababli:

- `oʻzbek`, `o‘zbek`, `o'zbek` — bir xil;
- `özbek` (yangi alifbo) — `o'zbek` ga aylanadi;
- `ўзбек` (kirill) — `o'zbek` ga aylanadi.

Bazada va ekranda har doim **asl** matn turadi; normallaştirilgan nusxa faqat modelga beriladi.

## 7. Embedding moduli

`search/services/embedding.py`:

- `XlmrTokenizer` — modelning asl SentencePiece fayli bilan tokenlaş; id'larni XLM-RoBERTa luğatiga moslaydi (`<s>`=0, `<pad>`=1, `</s>`=2, `<unk>`=3, qolganlari +1) va 512 tokenda kesadi.
- `OnnxEncoder` — tokenlar → ONNX Runtime'da transformer → padding'siz örtaça (mean pooling) → L2 normallaştiriş.
- `EmbeddingService` — yuqori daraja: E5 prefikslari, normallaştiriş, uzunlik böyiça saralangan batch'lar, progress, sörovlar keşi, modelni bir marta (ip-xavfsiz) yuklaş.
- `get_embedding_service()` — jarayon böyiça yagona nusxa (singleton). Testlarda `set_embedding_service()` bilan soxta model qöyiladi.

Model fayllari (`onnx/model.onnx`, `sentencepiece.bpe.model`) Hugging Face'dan aniq commit (`EMBEDDING_MODEL_REVISION`) böyiça yuklanadi va `hf_cache` volume'ida saqlanadi. ONNX Runtime telemetriyasi import qilinişidan oldin öçiriladi (`ORT_DISABLE_TELEMETRY=1`).

## 8. Interfeys

- Server tomonda Django şablonlari: sahifa JavaScript'siz ham işlaydi.
- HTMX: qidiruv formasi `hx-get` bilan faqat natijalar blokini almaştiradi va URL'ni yangilaydi (`hx-push-url`); hujjatlar jadvali faqat qayta işlanayotgan hujjat bor bölsa har 2 soniyada yangilanadi (`hx-trigger="every 2s"`); öçiriş va qayta indekslaş `hx-post` + `hx-confirm`.
- CSRF token `base.html` da `hx-headers` orqali har bir HTMX söroviga qöşiladi.

## 9. Sozlamalar

Barça sozlamalar `config/settings.py` da muhit özgaruvçilaridan öqiladi (`env_str`, `env_int`, `env_bool` ...); böş qiymat standart qiymatni bildiradi. Töliq röyxat izohlari bilan: `.env.example`.

## 10. Testlar qayerda

| Fayl | Nimani tekşiradi |
|---|---|
| `apps/documents/tests/test_upload.py` | PDF tekşiruvi, dublikat, fayl nomi, yuklaş view'i |
| `apps/documents/tests/test_pdf_extraction.py` | Matn ajratiş, sarlavha/sahifa raqami tozalaş, skaner |
| `apps/documents/tests/test_indexing.py` | Konveyer, holatlar, hujjatni egallaş, öçirilgan hujjat, gap vektorlari, model almaşişi |
| `apps/documents/tests/test_tasks.py` | Celery: commit'dan keyin yuboriş, Redis işlamasa, takroriy xabar, worker işga tuşişi |
| `apps/documents/tests/test_lifecycle.py` | Öçiriş, qayta indekslaş, PDF beriş, `HEAD` sörovlari |
| `apps/search/tests/test_text_normalization.py` | Apostrof, kirill, yangi alifbo, eski şriftlar |
| `apps/search/tests/test_chunking.py` | Gaplar, token çegarasi, overlap |
| `apps/search/tests/test_embedding.py` | Prefikslar, batch, keş, mean pooling (soxta ONNX sessiyasi bilan) |
| `apps/search/tests/test_semantic_search.py` | Tartib, foiz = kosinus, top-10, takrorlar, belgilaş, sahifalar |
| `tests/test_model_integration.py` | Haqiqiy model bilan (ixtiyoriy, `RUN_MODEL_TESTS=1`) |

## 11. Tez-tez uçraydigan özgartirişlar

| Vazifa | Qayerda |
|---|---|
| Boşqa 384 ölçamli model | `.env`: `EMBEDDING_MODEL`, `EMBEDDING_ONNX_FILE` (hujjatlar avtomatik qayta indekslanadi) |
| Boşqa ölçamli model (768, 1024) | `EMBEDDING_DIMENSION` + `VectorField` migratsiyasi + qayta indekslaş |
| Parça hajmi | `.env`: `CHUNK_MAX_TOKENS`, `CHUNK_OVERLAP_TOKENS`; söng hujjatlarni qayta indekslaş va `make evaluate` |
| OCR qöşiş | `pdf_extraction.extract_pages`: matnsiz, lekin rasmli sahifa uçun `page.get_textpage_ocr(...)` |
| Hybrid (kalit söz + vektor) qidiruv | `semantic_search.semantic_search`: PostgreSQL full-text natijalarini RRF bilan birlaştiriş |
| Interfeys matnlari | `templates/` va `services/` dagi foydalanuvçiga körinadigan xabarlar |
