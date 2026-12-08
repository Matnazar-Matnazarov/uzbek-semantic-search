# Testlaş

## 1. Test arxitekturasi

Testlar `pytest` va `pytest-django` asosida yozilgan. Ular haqiqiy PostgreSQL + pgvector bazasida işlaydi (SQLite emas), çunki vektor qidiruvi, şartli `UPDATE` bilan hujjatni egallaş va `CASCADE` öçiriş aynan PostgreSQL xatti-harakatiga boğliq.

Testlar uç qatlamga bölingan:

| Qatlam | Qayerda | Model | Tezlik |
|---|---|---|---|
| Unit testlar | `apps/*/tests/` | `FakeEmbeddingService` (soxta model) | ~1–2 soniya (hammasi) |
| Model integratsiya testlari | `tests/test_model_integration.py` | haqiqiy `multilingual-e5-small` (ONNX) | qöşimça ~2 soniya (model yuklanişi bilan) |
| Qidiruv sifatini baholaş | `python manage.py evaluate_search` | haqiqiy model + haqiqiy PDF'lar | hujjatlar hajmiga boğliq |

### Soxta embedding modeli

`conftest.py` dagi `FakeEmbeddingService` haqiqiy `EmbeddingService` sinfidan meros oladi va faqat neyron tarmoq çaqiruvini almaştiradi: matndagi sözlarni (5 harfli özak böyiça) xeşlab, 384 ölçamli normallangan "bag-of-words" vektor yasaydi. Natijada:

- prefikslar, normallaştiriş, batch'laş, keş kabi `EmbeddingService` mantiqi **haqiqiy kod** bilan test qilinadi;
- natijalar deterministik (har safar bir xil) va testlar internet hamda 470 MB modelsiz işlaydi;
- tartiblaş, top-10, sahifa raqamlari kabi qidiruv mantiqi tekşiriladi.

Bu soxta model faqat testlarda işlatiladi. Ilovaning özida kalit söz qidiruvi yöq.

### Test PDF'lari

Test PDF fayllari repozitoriyda saqlanmaydi: ular testning özida PyMuPDF yordamida yaratiladi (`conftest.build_pdf`). Şu tariqa böş sahifa, faqat rasmdan iborat (skanerlangan) sahifa, takrorlanuvçi sarlavha va sahifa raqami kabi aniq holatlar boşqariladi.

## 2. Unit testlar nimani tekşiradi

**Hujjatlarni boşqariş** (`apps/documents/tests/test_upload.py`, `test_lifecycle.py`)
- töğri PDF saqlanadi, `pending` holatida navbatga qöyiladi, diskda tasodifiy nom bilan yoziladi;
- bir vaqtda bir neçta fayl yuklaş;
- notöğri kengaytma, böş fayl, PDF imzosi yöq fayl, buzilgan PDF, notöğri MIME turi rad etiladi;
- hajm va sahifalar soni çegaralari;
- SHA-256 böyiça dublikat (boşqa nom bilan yuklansa ham) aniqlanadi;
- fayl nomidagi `../../` va boşqaruv belgilari tozalanadi;
- öçiriş parçalarni (CASCADE) va diskdagi faylni öçiradi; faqat `POST` bilan;
- qayta indekslaş faqat `ready`/`failed` holatida ruxsat etiladi, ikki marta bosiş xavfsiz;
- PDF faqat `id` böyiça beriladi, mavjud bölmagan hujjat — 404;
- holat jadvali faqat qayta işlanayotgan hujjat bölsa yangilanib turadi.

**PDF qayta işlaş** (`test_pdf_extraction.py`, `test_indexing.py`)
- matn sahifama-sahifa ajratiladi, asl sahifa raqamlari saqlanadi;
- böş sahifalar alohida hisoblanadi;
- skanerlangan PDF `failed` holatiga "skanerlangan" xabari bilan ötadi;
- takrorlanuvçi sarlavha, sahifa raqami va mundarija nuqtalari olib taşlanadi;
- töliq konveyer: holatlar ketma-ketligi `pending → extracting → indexing → ready`;
- qayta indekslaş eski parçalarni yangilariga almaştiradi;
- kutilmagan xatolik va fayl yöqolişi `failed` holati bilan yakunlanadi (worker yiqilmaydi);
- indekslaş vaqtida öçirilgan hujjat qayta "tirilmaydi";
- hujjatni faqat bir marta egallaş mumkin (takroriy xabar, tayyor yoki öçirilgan hujjat); uzilib qolgan hujjatlar navbatga qaytariladi;
- har bir parça bilan uning gaplari vektorlari saqlanadi; hujjatda `embedding_model` yoziladi;
- boşqa model bilan indekslangan hujjatlar avtomatik qayta navbatga qöyiladi.

**Celery vazifalari** (`apps/documents/tests/test_tasks.py`). Redis kerak emas: `delay` yozib oluvçi funksiya bilan almaştiriladi, vazifa esa `apply()` bilan jarayon içida bajariladi.
- yuklangan va qayta indekslanadigan hujjat uçun vazifa faqat commit'dan keyin yuboriladi;
- Redis işlamasa yuklaş xatosiz ötadi, hujjat `pending` qoladi;
- vazifa hujjatni indekslaydi; takroriy xabar va öçirilgan hujjat uçun xabar `skipped` bilan tugaydi, model qayta çaqirilmaydi;
- worker işga tuşganda uzilib qolgan va eskirgan hujjatlar `pending` ga qaytadi va barça `pending` hujjatlar eng eskisidan boşlab navbatga yuboriladi.

**Chunking** (`apps/search/tests/test_chunking.py`)
- gaplarga böliş va qisqartmalar (`2024 y.`); yangi alifbo boş harflari (Ö, Ş ...) bilan boşlangan gaplar;
- tokenlar çegarasi, overlap borligi, overlap 0 bölganda takror yöqligi;
- qisqa "dum"ni oldingi parçaga qöşiş;
- juda uzun gapni bölaklaş;
- parçalar sahifalarni aralaştirmasligi;
- notöğri parametrlar rad etilişi.

**Embedding** (`test_embedding.py`)
- parçalarga `passage: `, sörovga `query: ` prefiksi qöşiladi;
- vektor ölçami, `float32` turi va uzunligi 1 ga teng (normallangan);
- batch'lar soni, progress çaqiruvlari; batch'lar uzunlik böyiça tuzilsa ham natija kiriş tartibida qaytadi;
- klassik lotin, yangi alifbo va kirill yozuvidagi bir xil sörov modelga aynan bir xil matn bölib boradi;
- `XlmrTokenizer`: SentencePiece id'lari XLM-RoBERTa luğatiga töğri siljitiladi, `<s>`/`</s>` qöşiladi, 512 tokenda kesiladi;
- `OnnxEncoder`: soxta ONNX sessiyasi bilan padding `<pad>` id'si bilan töldirilişi, örtaça hisobga kirmasligi va vektor normallanişi;
- `model_id` (model, commit, ONNX fayl), sörov keşi, model faqat bir marta yuklanişi, model ölçami mos kelmasligi aniqlanişi.

**Semantik qidiruv** (`test_semantic_search.py`)
- natijalar öxşaşlik kamayiş tartibida, `rank` 1 dan boşlab;
- körsatilgan öxşaşlik NumPy bilan alohida hisoblangan kosinus öxşaşligiga teng;
- top-10 çegarasi;
- bitta sahifaning ustma-ust parçalari birlaştiriladi;
- tayyor bölmagan hujjatlar qidiruvga kirmaydi; böş indeksda model çaqirilmaydi;
- notöğri sörovlar (böş, 1 belgi, faqat tiniş belgisi, 500 dan uzun) rad etiladi;
- eng mos gap oldindan saqlangan gap vektorlari böyiça belgilanadi va bunda model **çaqirilmaydi**; gap vektorlari yöq parça belgilaşsiz körsatiladi;
- yangi alifbodagi sörov klassik yozuvdagi sörov bilan aynan bir xil natija beradi;
- sahifa, HTMX fragmenti, xato va böş holatlar özbekça körsatiladi.

**Matn normallaştiriş** (`test_text_normalization.py`)
- barça apostrof turlari birxillaştiriladi;
- kirill → lotin transliteratsiyasi (`Ўзбекистон → O'zbekiston`, `Ер → Yer`, `ЎЗБЕКИСТОН → O'ZBEKISTON` va h.k.);
- yangi alifbo → klassik lotin (`Özbekiston → O'zbekiston`, `Şahar → Shahar`, `ŞAHAR → SHAHAR`, `Ç`, `Ğ`);
- rusça va inglizça matn özgartirilmaydi;
- eski şrift glif'lari lotin sözlarda tuzatiladi (`måhnat → mehnat`, `to'lanadiQ → to'lanadi?`), haqiqiy kirillça sözlarga esa tegilmaydi;
- öqib bölmaydigan matn (`аааа аааа`, bir harfli belgilar zanjiri) aniqlanadi, Private Use Area belgilari olib taşlanadi.

**HTTP** (`test_lifecycle.py`)
- faqat öqiydigan sahifalar (qidiruv, hujjatlar, `/healthz/`) `HEAD` söroviga ham `200` qaytaradi (monitoring va proxy'lar uçun).

## 3. Integratsiya testlari (haqiqiy model)

`tests/test_model_integration.py` haqiqiy `multilingual-e5-small` modelini yuklaydi va tekşiradi:

- vektor ölçami 384 va normasi 1;
- "iş haqi qanday hisoblanadi" sörovi sözma-söz mos kelmaydigan "Xodimning oylik mehnat haqi ... aniqlanadi" parçasini inflyatsiya va geografiya haqidagi parçalardan yuqori qöyadi;
- "inflyatsiya nimani anglatadi" sörovi "inflyatsiya" sözi yöq ta'rifni topadi;
- kirillça sörov lotinça parçani topadi;
- yangi alifbodagi sörov klassik yozuvdagi sörov bilan bir xil vektor oladi;
- töliq zanjir: PDF → indekslaş → "maoş qanday hisoblanadi" sörovi kerakli sahifani birinçi öringa çiqaradi.

Model yuklanişi oğir bölgani uçun bu testlar ixtiyoriy: `RUN_MODEL_TESTS=1` bölmasa ötkazib yuboriladi (`skipped`).

## 4. Testlarni işga tuşiriş

### Docker orqali (tavsiya etiladi, heç narsa örnatiş şart emas)

```bash
make init                          # .env yöq bölsa yaratadi
make test
# yoki
docker compose --profile test run --rm --build test
```

Haqiqiy model testlari bilan (model `hf_cache` volume'idan olinadi, ya'ni ilova kamida bir marta `make up` bilan işga tuşirilgan bölişi kerak):

```bash
docker compose --profile test run --rm --build -e RUN_MODEL_TESTS=1 test
```

### Lokal (uv bilan)

```bash
uv sync                                    # Python 3.12 + barça kutubxonalar
docker run -d --name uss-test-db -p 55432:5432 \
  -e POSTGRES_DB=semantic_search -e POSTGRES_USER=semantic_search -e POSTGRES_PASSWORD=semantic_search \
  pgvector/pgvector:pg17
export DJANGO_DEBUG=1 POSTGRES_PORT=55432
uv run pytest                              # unit testlar
RUN_MODEL_TESTS=1 uv run pytest -m model   # haqiqiy model bilan
uv run ruff check . && uv run ruff format --check .
```

## 5. Qidiruv sifatini baholaş

`evaluate_search` buyruği sörovlar röyxatini haqiqiy indeks böyiça bajaradi va natijalarni ekranga, JSON va Markdown fayllarga çiqaradi:

```bash
make evaluate
# yoki töliq:
docker compose exec web python manage.py evaluate_search docs/evaluation/queries.txt \
    --top 10 --gold docs/evaluation/gold.json --json /tmp/results.json --markdown /tmp/results.md
```

| Fayl | Mazmuni |
|---|---|
| `docs/evaluation/queries.txt` | 11 ta sinov sörovi: yangi alifboda, bittasi klassik lotinda (xuddi şu savol), bittasi kirillda |
| `docs/evaluation/gold.json` | 8 ta sörov uçun qölda tekşirilgan mos sahifalar (hujjat + sahifa) |
| `docs/evaluation/results.md` | Oxirgi baholaşning töliq top-10 jadvallari |

`--gold` berilsa, buyruq har bir sörov uçun birinçi mos natija örnini, top-10 dagi mos natijalar sonini va umumiy **MRR** (Mean Reciprocal Rank) ni hisoblaydi. Buning uçun töliq tartib kerak, şuning uçun bu rejimda barça parçalar tartiblanadi (faqat top-10 emas). Bu körsatkiç chunking parametrlarini va `float32`/`int8` modelni tanlaşda işlatilgan ([SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parçalarga-böliş)).

Gold sahifalar kalit sözlar böyiça qidirib, keyin sahifalarni öqib belgilangan. Röyxat töliq bölmasligi mumkin, şuning uçun MRR mutlaq sifat bahosi emas, sozlamalarni bir-biri bilan soliştiriş vositasi.

README'dagi "Sinov natijalari" bölimi şu buyruq çiqişidan olingan va natijalar PDF'dagi sahifalar bilan qölda soliştirilgan.

## 6. Oxirgi işga tuşiriş natijalari

2026-yil 9-dekabr holatiga:

| Qayerda | Buyruq | Natija |
|---|---|---|
| Docker | `docker compose --profile test run --rm --build -e RUN_MODEL_TESTS=1 test` | `149 passed in 8.24s` |
| Docker | `make test` (model testlarisiz) | `136 passed, 7 skipped in 1.49s` |
| Lokal (PostgreSQL 17 + pgvector) | `pytest` | `136 passed, 7 skipped in 1.11s` |
| Lokal | `ruff check .` / `ruff format --check .` | `All checks passed!` / `62 files already formatted` |

Qidiruv sifatini baholaş (7 ta hujjat, 2032 parça, `onnx/model.onnx`): 7 ta asosiy sörov böyiça MRR = 0.542, 7 tadan 5 tasida mos sahifa top-10 da; klassik yozuvdagi nusxa bilan 8 ta sörov böyiça MRR = 0.536 (nusxa yangi alifbodagi sörov bilan bir xil örinni beradi). Töliq tahlil: README, "Sinov natijalari".
