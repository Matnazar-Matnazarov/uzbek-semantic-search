# Testlash

## 1. Test arxitekturasi

Testlar `pytest` va `pytest-django` asosida yozilgan. Ular haqiqiy PostgreSQL + pgvector bazasida ishlaydi (SQLite emas), chunki vektor qidiruvi, `SKIP LOCKED` navbati va `CASCADE` o'chirish aynan PostgreSQL xatti-harakatiga bog'liq.

Testlar uch qatlamga bo'lingan:

| Qatlam | Qayerda | Model | Tezlik |
|---|---|---|---|
| Unit testlar | `apps/*/tests/` | `FakeEmbeddingService` (soxta model) | ~8–12 soniya (hammasi) |
| Model integratsiya testlari | `tests/test_model_integration.py` | haqiqiy `multilingual-e5-small` | qo'shimcha ~5–10 soniya (model yuklanishi bilan) |
| Qidiruv sifatini baholash | `python manage.py evaluate_search` | haqiqiy model + haqiqiy PDF'lar | hujjatlar hajmiga bog'liq |

### Soxta embedding modeli

`conftest.py` dagi `FakeEmbeddingService` haqiqiy `EmbeddingService` sinfidan meros oladi va faqat neyron tarmoq chaqiruvini almashtiradi: matndagi so'zlarni (5 harfli o'zak bo'yicha) xeshlab, 384 o'lchamli normallangan "bag-of-words" vektor yasaydi. Natijada:

- prefikslar, normallashtirish, batch'lash, kesh kabi `EmbeddingService` mantiqi **haqiqiy kod** bilan test qilinadi;
- natijalar deterministik (har safar bir xil) va testlar internet hamda 470 MB modelsiz ishlaydi;
- tartiblash, top-10, sahifa raqamlari kabi qidiruv mantiqi tekshiriladi.

Bu soxta model faqat testlarda ishlatiladi. Ilovaning o'zida kalit so'z qidiruvi yo'q.

### Test PDF'lari

Test PDF fayllari repozitoriyda saqlanmaydi: ular testning o'zida PyMuPDF yordamida yaratiladi (`conftest.build_pdf`). Shu tariqa bo'sh sahifa, faqat rasmdan iborat (skanerlangan) sahifa, takrorlanuvchi sarlavha va sahifa raqami kabi aniq holatlar boshqariladi.

## 2. Unit testlar nimani tekshiradi

**Hujjatlarni boshqarish** (`apps/documents/tests/test_upload.py`, `test_lifecycle.py`)
- to'g'ri PDF saqlanadi, `pending` holatida navbatga qo'yiladi, diskda tasodifiy nom bilan yoziladi;
- bir vaqtda bir nechta fayl yuklash;
- noto'g'ri kengaytma, bo'sh fayl, PDF imzosi yo'q fayl, buzilgan PDF, noto'g'ri MIME turi rad etiladi;
- hajm va sahifalar soni chegaralari;
- SHA-256 bo'yicha dublikat (boshqa nom bilan yuklansa ham) aniqlanadi;
- fayl nomidagi `../../` va boshqaruv belgilari tozalanadi;
- o'chirish parchalarni (CASCADE) va diskdagi faylni o'chiradi; faqat `POST` bilan;
- qayta indekslash faqat `ready`/`failed` holatida ruxsat etiladi, ikki marta bosish xavfsiz;
- PDF faqat `id` bo'yicha beriladi, mavjud bo'lmagan hujjat — 404;
- holat jadvali faqat qayta ishlanayotgan hujjat bo'lsa yangilanib turadi.

**PDF qayta ishlash** (`test_pdf_extraction.py`, `test_indexing.py`)
- matn sahifama-sahifa ajratiladi, asl sahifa raqamlari saqlanadi;
- bo'sh sahifalar alohida hisoblanadi;
- skanerlangan PDF `failed` holatiga "skanerlangan" xabari bilan o'tadi;
- takrorlanuvchi sarlavha, sahifa raqami va mundarija nuqtalari olib tashlanadi;
- to'liq konveyer: holatlar ketma-ketligi `pending → extracting → indexing → ready`;
- qayta indekslash eski parchalarni yangilariga almashtiradi;
- kutilmagan xatolik va fayl yo'qolishi `failed` holati bilan yakunlanadi (worker yiqilmaydi);
- indekslash vaqtida o'chirilgan hujjat qayta "tirilmaydi";
- navbat eng eski hujjatni bir marta beradi; uzilib qolgan hujjatlar navbatga qaytariladi;
- `run_indexer --once` navbatni qayta ishlaydi.

**Chunking** (`apps/search/tests/test_chunking.py`)
- gaplarga bo'lish va qisqartmalar (`2024 y.`);
- tokenlar chegarasi, overlap borligi, overlap 0 bo'lganda takror yo'qligi;
- qisqa "dum"ni oldingi parchaga qo'shish;
- juda uzun gapni bo'laklash;
- parchalar sahifalarni aralashtirmasligi;
- noto'g'ri parametrlar rad etilishi.

**Embedding** (`test_embedding.py`)
- parchalarga `passage: `, so'rovga `query: ` prefiksi qo'shiladi;
- vektor o'lchami, `float32` turi va uzunligi 1 ga teng (normallangan);
- batch'lar soni va progress chaqiruvlari;
- apostrof va kirill matni bir xil normallashtiriladi;
- so'rov keshi, model faqat bir marta yuklanishi, model o'lchami mos kelmasligi aniqlanishi.

**Semantik qidiruv** (`test_semantic_search.py`)
- natijalar o'xshashlik kamayish tartibida, `rank` 1 dan boshlab;
- ko'rsatilgan o'xshashlik NumPy bilan alohida hisoblangan kosinus o'xshashligiga teng;
- top-10 chegarasi;
- bitta sahifaning ustma-ust parchalari birlashtiriladi;
- tayyor bo'lmagan hujjatlar qidiruvga kirmaydi; bo'sh indeksda model chaqirilmaydi;
- noto'g'ri so'rovlar (bo'sh, 1 belgi, faqat tinish belgisi, 500 dan uzun) rad etiladi;
- eng mos gap belgilanadi;
- sahifa, HTMX fragmenti, xato va bo'sh holatlar o'zbekcha ko'rsatiladi.

**Matn normallashtirish** (`test_text_normalization.py`)
- barcha apostrof turlari birxillashtiriladi;
- kirill → lotin transliteratsiyasi (`Ўзбекистон → O'zbekiston`, `Ер → Yer`, `ЎЗБЕКИСТОН → O'ZBEKISTON` va h.k.);
- ruscha matn o'zgartirilmaydi;
- eski shrift glif'lari lotin so'zlarda tuzatiladi (`måhnat → mehnat`, `to'lanadiQ → to'lanadi?`), haqiqiy kirillcha so'zlarga esa tegilmaydi;
- o'qib bo'lmaydigan matn (`аааа аааа`, bir harfli belgilar zanjiri) aniqlanadi, Private Use Area belgilari olib tashlanadi.

**HTTP** (`test_lifecycle.py`)
- faqat o'qiydigan sahifalar (qidiruv, hujjatlar, `/healthz/`) `HEAD` so'roviga ham `200` qaytaradi (monitoring va proxy'lar uchun).

## 3. Integratsiya testlari (haqiqiy model)

`tests/test_model_integration.py` haqiqiy `multilingual-e5-small` modelini yuklaydi va tekshiradi:

- vektor o'lchami 384 va normasi 1;
- "ish haqi qanday hisoblanadi" so'rovi so'zma-so'z mos kelmaydigan "Xodimning oylik mehnat haqi ... aniqlanadi" parchasini inflyatsiya va geografiya haqidagi parchalardan yuqori qo'yadi;
- "inflyatsiya nimani anglatadi" so'rovi "inflyatsiya" so'zi yo'q ta'rifni topadi;
- kirillcha so'rov lotincha parchani topadi;
- to'liq zanjir: PDF → indekslash → "maosh qanday hisoblanadi" so'rovi kerakli sahifani birinchi o'ringa chiqaradi.

Model yuklanishi og'ir bo'lgani uchun bu testlar ixtiyoriy: `RUN_MODEL_TESTS=1` bo'lmasa o'tkazib yuboriladi (`skipped`).

## 4. Testlarni ishga tushirish

### Docker orqali (tavsiya etiladi, hech narsa o'rnatish shart emas)

```bash
make init                          # .env yo'q bo'lsa yaratadi
make test
# yoki
docker compose --profile test run --rm --build test
```

Haqiqiy model testlari bilan (model `hf_cache` volume'idan olinadi, ya'ni ilova kamida bir marta `make up` bilan ishga tushirilgan bo'lishi kerak):

```bash
docker compose --profile test run --rm --build -e RUN_MODEL_TESTS=1 test
```

### Lokal (uv bilan)

```bash
uv sync                                    # Python 3.12 + barcha kutubxonalar
docker run -d --name uss-test-db -p 55432:5432 \
  -e POSTGRES_DB=semantic_search -e POSTGRES_USER=semantic_search -e POSTGRES_PASSWORD=semantic_search \
  pgvector/pgvector:pg17
export DJANGO_DEBUG=1 POSTGRES_PORT=55432
uv run pytest                              # unit testlar
RUN_MODEL_TESTS=1 uv run pytest -m model   # haqiqiy model bilan
uv run ruff check . && uv run ruff format --check .
```

## 5. Qidiruv sifatini baholash

`evaluate_search` buyrug'i so'rovlar ro'yxatini haqiqiy indeks bo'yicha bajaradi va natijalarni ekranga, JSON va Markdown fayllarga chiqaradi:

```bash
make evaluate
# yoki to'liq:
docker compose exec web python manage.py evaluate_search docs/evaluation/queries.txt \
    --top 10 --gold docs/evaluation/gold.json --json /tmp/results.json --markdown /tmp/results.md
```

| Fayl | Mazmuni |
|---|---|
| `docs/evaluation/queries.txt` | 10 ta sinov so'rovi (lotin va kirill) |
| `docs/evaluation/gold.json` | 7 ta so'rov uchun qo'lda tekshirilgan mos sahifalar (hujjat + sahifa) |
| `docs/evaluation/results.md` | Oxirgi baholashning to'liq top-10 jadvallari |

`--gold` berilsa, buyruq har bir so'rov uchun birinchi mos natija o'rnini, top-10 dagi mos natijalar sonini va umumiy **MRR** (Mean Reciprocal Rank) ni hisoblaydi. Buning uchun to'liq tartib kerak, shuning uchun bu rejimda barcha parchalar tartiblanadi (faqat top-10 emas). Bu ko'rsatkich chunking parametrlarini tanlashda ishlatilgan ([SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parchalarga-bolish)).

Gold sahifalar kalit so'zlar bo'yicha qidirib, keyin sahifalarni o'qib belgilangan. Ro'yxat to'liq bo'lmasligi mumkin, shuning uchun MRR mutlaq sifat bahosi emas, sozlamalarni bir-biri bilan solishtirish vositasi.

README'dagi "Sinov natijalari" bo'limi shu buyruq chiqishidan olingan va natijalar PDF'dagi sahifalar bilan qo'lda solishtirilgan.

## 6. Oxirgi ishga tushirish natijalari

2026-yil 9-dekabr holatiga:

| Qayerda | Buyruq | Natija |
|---|---|---|
| Lokal (uv, PostgreSQL 17 + pgvector) | `RUN_MODEL_TESTS=1 pytest` | `122 passed in 16.95s` |
| Lokal | `pytest` (model testlarisiz) | `116 passed, 6 skipped` |
| Docker | `docker compose --profile test run --rm --build -e RUN_MODEL_TESTS=1 test` | `122 passed in 23.08s` |
| Lokal | `ruff check .` / `ruff format --check .` | `All checks passed!` / `59 files already formatted` |

Qidiruv sifatini baholash (7 ta hujjat, 2032 parcha): MRR = 0.542, 7 ta so'rovdan 5 tasida mos sahifa top-10 da. To'liq tahlil: README, "Sinov natijalari".
