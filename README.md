# Özbekça PDF hujjatlar böyiça semantik qidiruv

Özbek tilidagi PDF kitob, qöllanma va hujjatlar içidan **ma'no böyiça** qidiruvçi, öz serveringizda işlaydigan veb-ilova. Foydalanuvçi söz, ibora yoki töliq gap yozadi. Tizim matnda aynan şu sözlar bölmasa ham, mazmunan eng yaqin 10 ta parçani hujjat nomi, sahifa raqami va öxşaşlik foizi bilan körsatadi.

> Masalan, kirill yozuvidagi **«Ишсизлик даражаси қандай ҳисобланади?»** sörovi lotin yozuvidagi darslikdan işsizlik me'yori formulasini topadi, **«Kreditlar narxlarga qanday ta'sir qiladi?»** sörovi esa "inflyatsiya" sözi yozilmagan bölsa ham kreditlar va inflyatsiya haqidagi tadqiqot sahifalarini çiqaradi. Real natijalar: [Sinov natijalari](#sinov-natijalari).

![Qidiruv natijalari](docs/screenshots/01-search-ish-haqi.png)

<!-- TOC -->
- [Asosiy imkoniyatlar](#asosiy-imkoniyatlar)
- [Işga tuşiriş](#işga-tuşiriş)
- [Foydalaniş](#foydalaniş)
- [Tanlangan yondaşuv va sabablari](#tanlangan-yondaşuv-va-sabablari)
- [Öxşaşlik foizi qanday hisoblanadi](#öxşaşlik-foizi-qanday-hisoblanadi)
- [Sinov natijalari](#sinov-natijalari)
- [Tizim qaysi holatlarda yaxşi işlamaydi va uni qanday yaxşilaş mumkin](#tizim-qaysi-holatlarda-yaxşi-işlamaydi-va-uni-qanday-yaxşilaş-mumkin)
- [Testlar](#testlar)
- [Hujjatlar](#hujjatlar)
<!-- /TOC -->

## Asosiy imkoniyatlar

**Hujjatlar**
- Bir vaqtning özida bir neçta PDF yuklaş (fayl kengaytmasi, MIME turi, `%PDF` imzosi, hajm va sahifalar soni tekşiriladi).
- SHA-256 orqali dublikatlarni aniqlaş: bir xil fayl boşqa nom bilan yuklansa ham qayta qöşilmaydi.
- Hujjatlar röyxati: fayl nomi, hajmi, sahifalar soni, yuklangan sana va holati (*Kutilmoqda → Matn ajratilmoqda → Indekslanmoqda → Qidiruvga tayyor* yoki *Xatolik*). Holat va indekslaş foizi sahifani yangilamasdan, avtomatik yangilanadi.
- Hujjatni öçiriş (barça parçalari va vektorlari bilan birga) va qayta indekslaş.
- Tuşunarli xato xabarlari: buzilgan PDF, parolli PDF, matnsiz (skanerlangan) PDF va boşqalar.

**Qidiruv**
- Sahifa markazidagi katta qidiruv maydoni; natijalar sahifani qayta yuklamasdan çiqadi (HTMX), URL esa ulaşiş mumkin bölgan holda yangilanadi (`/?q=...`).
- Eng yaqin 10 ta natija öxşaşlik kamayiş tartibida: fayl nomi, **sahifa raqami**, matn parçasi, **öxşaşlik foizi**.
- Parça içida sörovga ma'no jihatidan eng yaqin gap ajratib körsatiladi (kalit söz böyiça emas, öşa model yordamida). Gap vektorlari indekslaşda hisoblab qöyiladi, şuning uçun bu qidiruvni sekinlaştirmaydi.
- "PDF'da N-sahifani oçiş" tugmasi PDF'ni brauzerda aynan şu sahifada oçadi.
- Bitta sahifaning ustma-ust tuşgan parçalari takror körsatilmaydi.
- Uç xil yozuv: klassik lotin, kirill va **2026-yilgi yangi alifbo** (Ö, Ğ, Ş, Ç). Hujjat qaysi yozuvda bölmasin, sörov istalgan yozuvda yozilişi mumkin: «Iş haqi», «Ish haqi» va «Иш ҳақи» aynan bir xil natija beradi. `oʻ`, `o‘`, `o'` kabi turli apostroflar ham bir xil hisoblanadi.
- Interfeys yangi alifboda.

**Infratuzilma**
- Pullik API yöq: `intfloat/multilingual-e5-small` modeli serverning özida, CPU'da ONNX Runtime bilan işlaydi (PyTorch va GPU kerak emas).
- Kam resurs: ilova image'i ~0.7 GB, web jarayoni ~0.6 GB RAM, qidiruv javobi ~20–30 ms ([docs/PERFORMANCE.md](docs/PERFORMANCE.md)).
- PostgreSQL + pgvector: hujjatlar, parçalar va vektorlar bitta bazada.
- Docker Compose va Makefile: lokal işga tuşiriş `make up`, production (Caddy + avtomatik HTTPS) `make prod DOMAIN=...` — boşqa heç narsa örnatiş şart emas.
- Serverdagi papkadan köp PDF'ni bir buyruq bilan import qiliş (`import_pdfs`) va qidiruv sifatini baholaş buyruği (`evaluate_search`).

## Arxitektura

```mermaid
flowchart LR
    B[Brauzer] -->|HTTP lokal| W[web: Django + Gunicorn]
    B -.->|HTTPS production| C[caddy] -.-> W
    W --> DB[(PostgreSQL + pgvector)]
    W -->|vazifa| R[(Redis)]
    R --> K[worker: Celery]
    K --> DB
    W --> F[(PDF fayllar)]
    K --> F
    W -.-> M[(e5 modeli keşi)]
    K -.-> M
```

1. **Yuklaş.** `web` faylni tekşiradi, tasodifiy nom bilan saqlaydi va `Kutilmoqda` holatida bazaga yozadi. Tranzaksiya yakunlangaç Redis orqali Celery'ga "şu hujjatni indeksla" vazifasi yuboriladi.
2. **Indekslaş.** `worker` (Celery) vazifani oladi va hujjatni şartli `UPDATE` bilan egallaydi (`pending` → `extracting`). Söng PyMuPDF bilan sahifama-sahifa matn ajratadi, tozalaydi, ~256 tokenlik ustma-ust parçalarga böladi, har bir parçani `passage:` prefiksi bilan vektorga aylantiradi va hammasini bitta tranzaksiyada pgvector'ga yozadi.
3. **Qidiruv.** Sörov `query:` prefiksi bilan vektorga aylantiriladi. PostgreSQL kosinus masofasi böyiça eng yaqin parçalarni qaytaradi, takrorlar olib taşlanadi va top 10 körsatiladi.

Batafsil: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Qatlam | Texnologiya |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Gunicorn |
| Frontend | Django Templates, HTMX 2, oddiy CSS (framework'siz) |
| Ma'lumotlar bazasi | PostgreSQL 17 + pgvector 0.8 |
| PDF | PyMuPDF |
| Embedding | `intfloat/multilingual-e5-small`: ONNX Runtime (CPU) + SentencePiece |
| Fon vazifalari | Celery 5, Redis 7 (broker) |
| Infratuzilma | Docker, Docker Compose |
| Sifat | pytest, pytest-django, Ruff |

## Işga tuşiriş

### Talablar

- Linux server, **Docker** va **Docker Compose v2.24+** (`docker compose version`), `make` (Debian/Ubuntu: `sudo apt install make`).
- Kamida 2 GB böş RAM (web ~0.6 GB, worker indekslaş paytida ~1.05 GB gaça) va 3 GB böş disk.
- Birinçi işga tuşişda internet (Docker image'lari va ~470 MB model yuklanadi). Keyin internet şart emas.

Python, PostgreSQL yoki pgvector'ni qölda örnatiş **kerak emas**.

### Lokal işga tuşiriş: bitta buyruq

```bash
git clone https://github.com/Matnazar-Matnazarov/uzbek-semantic-search.git
cd uzbek-semantic-search
make up
```

`make up` quyidagilarni bajaradi:
1. `.env` faylini `.env.example` asosida yaratadi va `DJANGO_SECRET_KEY` hamda `POSTGRES_PASSWORD` ga tasodifiy qiymat yozadi (mavjud `.env` dagi qiymatlarga tegmaydi);
2. Docker image'ni yiğadi, PostgreSQL + pgvector'ni kötaradi, migratsiyalarni bajaradi va modelni `hf_cache` volume'iga yuklaydi;
3. `web` va `worker` servislarini işga tuşiradi, `web` tayyor bölgunça kutadi va manzilni çiqaradi: **http://localhost:8000**.

Birinçi işga tuşiş internet tezligiga qarab bir neça daqiqa davom etadi (model ~470 MB). Keyingi işga tuşişlar bir neça soniya oladi.

`make` bölmasa:

```bash
cp .env.example .env          # DJANGO_SECRET_KEY va POSTGRES_PASSWORD ni özgartiring
docker compose up -d --build
```

### Production: Caddy va avtomatik HTTPS

Serverda domen bor bölsa (DNS `A` yozuvi serverga qaragan, 80 va 443 portlar oçiq):

```bash
make prod DOMAIN=search.example.uz
```

Bu buyruq `.env` ni production uçun sozlaydi (`SITE_ADDRESS`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS=1`) va ilovani [Caddy](https://caddyserver.com/) orqasida işga tuşiradi:

- Caddy Let's Encrypt sertifikatini özi oladi va yangilab turadi, HTTP'ni HTTPS'ga yönaltiradi, javoblarni siqadi (`zstd`/`gzip`);
- Django konteynerining porti taşqariga oçilmaydi: barça sörovlar faqat Caddy orqali keladi;
- yuklanadigan sörov hajmi `MAX_REQUEST_BODY` (standart 520 MB: 10 ta × 50 MB PDF) bilan çeklanadi.

Domen bölmasa, `make prod` Caddy'ni 80-portda oddiy HTTP bilan işga tuşiradi (`http://<server-ip>`). Tanlangan rejim `.env` dagi `COMPOSE_FILE` ga yoziladi, şuning uçun keyingi `make` va `docker compose` buyruqlari şu rejimda işlaydi. Lokal rejimga qaytiş: `make up`.

### Make buyruqlari

| Buyruq | Vazifasi |
|---|---|
| `make up` | Lokal işga tuşiriş (http://localhost:8000) |
| `make prod [DOMAIN=...]` | Production: Caddy + ilova, domen bölsa HTTPS |
| `make down` | Töxtatiş (baza, PDF va model saqlanib qoladi) |
| `make ps`, `make logs [S=worker]` | Holat va loglar |
| `make import [PDF_DIR=./data/pdfs]` | Serverdagi papkadan barça PDF'larni import qiliş |
| `make evaluate` | Qidiruv sifatini baholaş (`docs/evaluation/`) |
| `make test` | Testlarni Docker içida işga tuşiriş |
| `make backup` | Baza va PDF fayllar zaxira nusxasi (`./backups/`) |
| `make update` | `git pull` va joriy rejimda qayta işga tuşiriş |
| `make shell`, `make dbshell` | Django shell va `psql` |
| `make clean` | Konteynerlar va **barça ma'lumotlarni** öçiriş (tasdiq söraladi) |

`make` buyruğining özi töliq röyxatni çiqaradi. Server sozlamalari, zaxira nusxadan tiklaş va muammolarni hal qiliş: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

### Sozlamalar

Barça sozlamalar `.env` faylida. Eng muhimlari:

| Özgaruvçi | Standart | Izoh |
|---|---|---|
| `DJANGO_SECRET_KEY` | — | Majburiy; `make up`/`make prod` avtomatik yaratadi |
| `DJANGO_ALLOWED_HOSTS` | `*` | Server domeni/IP manzili |
| `APP_PORT` | `8000` | Lokal rejimdagi port |
| `SITE_ADDRESS` | `:80` | Production: `:80` (HTTP) yoki domen (avtomatik HTTPS) |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Hugging Face modeli (384 ölçamli) |
| `EMBEDDING_ONNX_FILE` | `onnx/model.onnx` | `onnx/model_qint8_avx512_vnni.onnx` — int8: xotira ~2 barobar kam, lekin sifat past ([PERFORMANCE.md](docs/PERFORMANCE.md)) |
| `CHUNK_MAX_TOKENS` / `CHUNK_OVERLAP_TOKENS` | `256` / `50` | Parça uzunligi va ustma-ust qismi (tajriba bilan tanlangan) |
| `SEARCH_HIGHLIGHT_SENTENCES` | `1` | Eng mos gapni ajratib körsatiş (`0` — indekslaş tezroq, belgilaş yöq) |
| `MAX_UPLOAD_SIZE_MB` | `50` | Bitta PDF hajmi çegarasi |

## Foydalaniş

1. **Hujjatlarim** sahifasiga öting va bir yoki bir neçta PDF tanlab **Yuklaş** tugmasini bosing.
2. Jadvalda holat *Kutilmoqda → Matn ajratilmoqda → Indekslanmoqda (N%) → Qidiruvga tayyor* bölib özgaradi.
3. **Qidiruv** sahifasida savolingizni yozing, masalan: *«Mehnat unumdorligini qanday aniqlaş mumkin?»*.
4. Natijada hujjat nomi, sahifa raqami, öxşaşlik foizi va parça körinadi. Sariq rang bilan sörovga eng yaqin gap belgilangan. **PDF'da N-sahifani oçiş** tugmasi asl hujjatni kerakli sahifada oçadi.

![Hujjatlar sahifasi](docs/screenshots/00-documents.png)

## Tanlangan yondaşuv va sabablari

**Semantik (vektor) qidiruv.** Kalit söz qidiruvi "iş haqi" va "mehnat haqi" yoki "maoş"ni boğlay olmaydi. Şuning uçun har bir matn parçasi neyron tarmoq yordamida 384 ölçamli vektorga aylantiriladi. Ma'nosi yaqin matnlarning vektorlari ham bir-biriga yaqin böladi. Sörov ham xuddi şunday vektorga aylantiriladi va unga eng yaqin parça vektorlari qidiriladi. Ilovada kalit söz böyiça "aldaş" yöq: natijalar faqat vektorlar yaqinligi böyiça tartiblanadi.

**Model: `intfloat/multilingual-e5-small`.**
- Köp tilli (özbek tili ham bor), aynan qidiruv vazifasi ("sörov → parça") uçun öqitilgan;
- kiçik (~470 MB): CPU'da işlaydi va GPU talab qilmaydi. PyTorch örniga ONNX Runtime işlatiladi: vektorlar bir xil, image 2.34 GB dan ~0.7 GB ga, web xotirasi ~1.1 GB dan ~0.6 GB ga tuşdi;
- MIT litsenziyasi, lokal işlaydi, API kalit kerak emas, hujjatlar serverdan taşqariga çiqmaydi.
- E5 qoidasiga köra parçalar `passage: ...`, sörovlar `query: ...` prefiksi bilan kodlanadi.

Kattaroq modellar (`multilingual-e5-base/large`, `bge-m3`) aniqroq, lekin CPU'da bir neça barobar sekin. Model `.env` orqali almaştiriladi.

**Chunking.** Model 512 tokendan keyingi matnni kesib taşlaydi, şuning uçun butun sahifa yoki kitob bitta vektor böla olmaydi. Har bir sahifa gaplar çegarasida ~256 tokenlik parçalarga bölinadi (tokenlar modelning öz tokenizatori bilan sanaladi). Bu qiymat real hujjatlarda 200, 256 va 380 tokenni soliştirib tanlangan (natijalar quyida). Qöşni parçalar ~50 token (1–2 gap) bilan ustma-ust tuşadi, şunda çegarada bölingan fikr yöqolmaydi. Parça heç qaçon ikki sahifani aralaştirmaydi, şuning uçun har bir natijaning aniq sahifa raqami bor.

**PostgreSQL + pgvector.** Vektorlar hujjatlar bilan bitta bazada: öçirişda parçalar `CASCADE` bilan yöqoladi, qayta indekslaş bitta tranzaksiyada bajariladi, zaxira nusxa bitta `pg_dump`. Bir neça ming parça uçun aniq (exact) qidiruv millisekundlarda bajariladi, şuning uçun taxminiy ANN indeks (HNSW) ataylab qöyilmagan.

**Fon jarayoni: Celery + Redis.** Indekslaş web sörovni bloklamasligi kerak, şuning uçun u Celery worker'ida bajariladi, Redis — xabar brokeri. Hujjat holatining yagona manbai baribir PostgreSQL: vazifa hujjatni şartli `UPDATE` bilan egallaydi, şuning uçun takroriy yoki eskirgan xabar hujjatni ikki marta indekslamaydi. Redis vaqtinça işlamasa ham yuklaş ötadi: hujjat `Kutilmoqda` holatida qoladi va worker işga tuşganda navbatga qayta qöyiladi. Batafsil: [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md), 9-bölim.

**Matnni tayyorlaş.** Apostroflar birxillaştiriladi (`oʻ`/`o‘`/`o’` → `o'`). Özbek kirill matni va yangi alifbodagi matn (`Iş` → `Ish`, `Özbek` → `O'zbek`) embedding uçun klassik lotinga keltiriladi: model şu yozuvda öqitilgan. Ekranda har doim asl matn körsatiladi. Har sahifada takrorlanuvçi sarlavhalar, sahifa raqamlari va mundarija nuqtalari olib taşlanadi. Eski şriftlar buzgan harflar tuzatiladi (`måhnat` → `mehnat`), öqib bölmaydigan bloklar esa indeksga kiritilmaydi.

Har bir qarorning muqobillari va murosalari: [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md). Algoritm bosqiçma-bosqiç: [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md).

## Öxşaşlik foizi qanday hisoblanadi

Sörov vektori **q** va parça vektori **p** orasidagi **kosinus öxşaşligi**:

$$
\cos(\mathbf{q}, \mathbf{p}) = \frac{\mathbf{q} \cdot \mathbf{p}}{\lVert \mathbf{q} \rVert \, \lVert \mathbf{p} \rVert}
$$

Vektorlar uzunligi 1 ga normallangani uçun bu oddiy skalyar köpaytma: $\cos(\mathbf{q}, \mathbf{p}) = \sum_i q_i p_i$. PostgreSQL'da pgvector'ning `<=>` operatori kosinus **masofasini** ($1 - \cos$) qaytaradi. Ilova esa quyidagini körsatadi:

$$
\text{Öxşaşlik foizi} = (1 - \text{masofa}) \times 100 = \cos(\mathbf{q}, \mathbf{p}) \times 100
$$

**Misol** (3 ölçamli soddalaştirilgan vektorlar): q = (0.6, 0.8, 0), p₁ = (0.8, 0.6, 0), p₂ = (0, 0.6, 0.8).
cos(q, p₁) = 0.48 + 0.48 = 0.96 → **96.0%**; cos(q, p₂) = 0.48 → **48.0%**. Demak, p₁ birinçi örinda.

**Muhim:**
- Foizga heç qanday sun'iy masştablaş yoki "kuçaytiriş" qöllanmaydi: bu bazadagi kosinus öxşaşligining aynan özi (test bilan tekşirilgan).
- Bu **ehtimollik emas** va "javob 85% töğri" degani emas. E5 modellarida ballar tor oraliqda töplanadi (quyidagi real natijalarga qarang), şuning uçun bitta sörov natijalarining **tartibi va özaro farqi** mutlaq qiymatdan muhimroq.

Töliq tuşuntiriş: [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md#7-kosinus-öxşaşligi-va-foiz).

## Sinov natijalari

Quyidagi natijalarning barçasi real hujjatlar va ilovaning özida olingan. Heç bir natija qölda tahrir qilinmagan. Sörovlar yangi alifboda yozilgan. Barça 11 ta sörovning (bittasi xuddi şu savolning klassik lotin yozuvidagi nusxasi) töliq top-10 jadvali: [docs/evaluation/results.md](docs/evaluation/results.md).

### Sinovda işlatilgan hujjatlar

Oçiq manbalardan olingan 7 ta özbekça PDF, jami **713 sahifa**, indeksda **2032 parça**. PDF fayllar repozitoriyga qöşilmagan (mualliflik huquqi). Ularni quyidagi havolalardan yuklab olib, "Hujjatlarim" sahifasi yoki `import_pdfs` buyruği orqali qöşiş mumkin.

| Ilovadagi fayl nomi | Sahifa | Yozuv | Hujjat | Manba |
|---|---|---|---|---|
| `cbu_kreditlar_va_inflyatsiya.pdf` | 15 | lotin | Markaziy bank: "Iqtisodiyotga ajratilayotgan kreditlar muddatlari va ularning inflyatsiyaga ta'siri" (2025) | [cbu.uz](https://cbu.uz/upload/iblock/9b6/j7ghs32v9ixhiuaeaphqh21hvr12fota/Kreditlar-va-inflyatsiya.pdf) |
| `cbu_pul_kredit_sharhi_2025_q1.pdf` | 55 | lotin | Markaziy bank: Pul-kredit siyosati şarhi, 2025-yil I çorak | [cbu.uz](https://cbu.uz/upload/medialibrary/d3e/rexh1clyf67zfiogbaeoksc524qrhb0p/Pul_kredit-siyosati-sharhi-_-I-chorak.pdf) |
| `cbu_pul_kredit_sharhi_2021_q2_kirill.pdf` | 55 | **kirill** | Markaziy bank: Pul-kredit siyosati şarhi, 2021-yil II çorak | [cbu.uz](https://cbu.uz/upload/iblock/4cf/2021-yil-II-chorak-_-Pul_kredit-siyesati-sharhi.pdf) |
| `sies_savdoda_ish_haqi.pdf` | 195 | lotin | B. A. Abdukarimov, "Ichki savdo iqtisodiyoti", darslik (2008) | [kitob.sies.uz](http://kitob.sies.uz/frontend/web/kitob/kitob_005fd09a1e60ebf.pdf) |
| `sies_statistika.pdf` | 272 | lotin | A. H. Ayubjonov, B. Sh. Akbarova, "Xalqaro statistika", öquv qöllanma (2019) | [kitob.sies.uz](http://kitob.sies.uz/frontend/web/kitob/kitob_0061440c466f71e.pdf) |
| `ziyouz_iqtisodiyot_asoslari.pdf` | 104 | lotin | M. Mahkamova va boşq., "Iqtisodiyot asoslari", darslik | [ziyouz.com](https://www.ziyouz.com/books/kollej_va_otm_darsliklari/iqtisodiyot/Iqtisodiyot%20asoslari%20(M.Mahkamova,%20I.Masteyeva,%20N.Yuldasheva).pdf) |
| `kokandsu_iqtisodiyot_nazariyasi_dasturi.pdf` | 17 | lotin | Qöqon davlat universiteti: "Iqtisodiyot nazariyasi" fanining öquv dasturi (2025) | [kokandsu.uz](https://kokandsu.uz/files/science_programs/1766484267_uz_IQTISODIYoT%20NAZARIYaSI.pdf) |

Hujjatlar ataylab har xil: tahliliy hisobot, darslik, öquv dasturi; zamonaviy va eski (2008) şriftlar; lotin va kirill yozuvi; jadval va formulalarga boy sahifalar. Indekslangan holat yuqoridagi "Hujjatlar sahifasi" skrinşotida.

### Sörovlar va natijalar

Jadvallarda top-5 natija körsatilgan. "Baho" ustunida natijani PDF'ning öşa sahifasini öqib, qölda bergan bahoyim: ✅ — savolga bevosita javob beradi, ➖ — mavzuga yaqin, lekin javob emas, ❌ — mos emas.

#### 1. «Iş haqi qanday hisoblanadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | sies_savdoda_ish_haqi.pdf | 11 | 89.3% | ➖ | Nominal va real iş haqi farqi tuşuntiriladi |
| 2 | sies_savdoda_ish_haqi.pdf | 48 | 88.5% | ✅ | Iş haqi fondini statistik-tajribaviy usulda aniqlaş |
| 3 | sies_savdoda_ish_haqi.pdf | 44 | 88.3% | ➖ | Örtaça iş haqi körsatkiçlari jadvali |
| 4 | sies_savdoda_ish_haqi.pdf | 12 | 88.2% | ➖ | Iş haqining funksiyalari |
| 5 | sies_savdoda_ish_haqi.pdf | 7 | 88.0% | ➖ | Mehnat haqi şakli va tizimlari qayerda belgilanişi |

Xuddi şu savol klassik yozuvda («Ish haqi qanday hisoblanadi?») yoki kirillda berilsa ham natija aynan bir xil: yozuvlar modelga berişdan oldin bitta körinişga keltiriladi. Top-10 ning 9 tasi iş haqi haqidagi darslikdan. Iş haqi qanday hisoblanişini bevosita tuşuntiruvçi sahifalardan uçtasi (48, 15, 14) top-10 da: 2-, 6- va 8-örinlarda.

![«Iş haqi qanday hisoblanadi?»](docs/screenshots/01-search-ish-haqi.png)

#### 2. «Inflyatsiya nimani anglatadi?»

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 88.0% | ✅ | "15.1. Inflyatsiya, uning o'lchamlari..." — inflyatsiyaning ta'rifi |
| 2 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 51 | 87.5% | ✅ | **Kirill** yozuvidagi atamalar luğati: "Инерцион инфляция – ...", "Инфляцион кутилмалар – ..." |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 24 | 87.0% | ✅ | "Inflyatsiyaning asosiy xususiyatlari tahlili" |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 85.9% | ✅ | Inflyatsiya turlari (yörğalovçi, giperinflyatsiya) |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.7% | ➖ | Inflyatsiyaga qarşi siyosat çoralari |

Eng yaxşi natija: lotinça sörov kirillça hujjatdagi ta'riflarni ham topdi.

![«Inflyatsiya nimani anglatadi?»](docs/screenshots/03-search-inflyatsiya.png)

#### 3. «Ишсизлик даражаси қандай ҳисобланади?» (kirill yozuvidagi sörov)

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 87.5% | ➖ | Işsizlikning oqibatlari (lotin yozuvida) |
| 2 | sies_savdoda_ish_haqi.pdf | 14 | 86.8% | ❌ | Iş haqi siyosati |
| 3 | sies_statistika.pdf | 92 | 86.5% | ➖ | "Aholining ish bilan ta'minlanish darajasi" körsatkiçlar röyxatida |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 71 | 86.5% | ✅ | Işsizlik me'yori formulasi: işsizlar soni / iş kuçi × 100% |
| 5 | sies_savdoda_ish_haqi.pdf | 48 | 86.3% | ❌ | Iş haqi fondi |

Kirillça sörov lotinça hujjatdagi aniq formulani 4-örinda topdi. Lekin top-10 ga "iş haqi" haqidagi parçalar ham aralaşgan: model "işsizlik" va "iş haqi"ni yaqin deb hisoblaydi.

![Kirillça sörov](docs/screenshots/09-search-kirill.png)

#### 4. «Kreditlar narxlarga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | cbu_kreditlar_va_inflyatsiya.pdf | 12 | 86.6% | ✅ | Oyma-oy kreditlar ösişi va inflyatsiya boğliqligi |
| 2 | cbu_pul_kredit_sharhi_2025_q1.pdf | 54 | 86.5% | ➖ | Yalpi talab omillari (davlat xarajatlari, budjet taqçilligi) |
| 3 | cbu_kreditlar_va_inflyatsiya.pdf | 3 | 86.3% | ✅ | Qisqa muddatli kreditlar yuqori inflyatsiyaga olib kelişi |
| 4 | cbu_kreditlar_va_inflyatsiya.pdf | 10 | 86.1% | ✅ | Kreditlarning inflyatsiyaga ta'siri va keçikişi (lag) testi |
| 5 | cbu_kreditlar_va_inflyatsiya.pdf | 13 | 86.1% | ✅ | Kredit turlari böyiça inflyatsiyaga ta'sir natijalari |

Sörovda "inflyatsiya" sözi yöq ("narxlar" deyilgan), lekin natijalarning aksariyati aynan şu mavzudagi tadqiqotdan.

![«Kreditlar narxlarga qanday ta'sir qiladi?»](docs/screenshots/08-search-kreditlar.png)

#### 5. «Çet eldan keladigan pul ötkazmalari aholi daromadiga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | cbu_pul_kredit_sharhi_2025_q1.pdf | 30 | 84.6% | ✅ | "Pul o'tkazmalarining ijobiy dinamikasi ... aholining umumiy real daromadlarining oshishiga xizmat qilib..." |
| 2 | sies_statistika.pdf | 169 | 84.2% | ❌ | Valuta kursi va kompaniya foydasi misoli |
| 3 | ziyouz_iqtisodiyot_asoslari.pdf | 36 | 84.2% | ❌ | Pul va tovar oqimlari (umumiy nazariya) |
| 4 | sies_savdoda_ish_haqi.pdf | 117 | 83.9% | ❌ | Foyda elastikligi formulasi |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 83.8% | ❌ | Inflyatsiya ta'rifi |

Kerakli gap (diagramma izohlari orasida joylaşgan) 1-örinda va ajratib körsatilgan. Qolgan natijalar zaif: bu mavzu indeksda faqat bir neça sahifada bor.

![«Pul ötkazmalari»](docs/screenshots/10-search-pul-otkazmalari.png)

#### 6. «Markaziy bank narxlar ösişini qanday jilovlaydi?»

| # | Hujjat | Sahifa | Öxşaşlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.1% | ➖ | Markaziy bankning vazifalari (milliy valuta mötadilligi) |
| 2 | ziyouz_iqtisodiyot_asoslari.pdf | 81 | 84.9% | ➖ | Markaziy bankning banklarga ta'sir qiliş usullari |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 48 | 84.6% | ❌ | Qimmatli qoğozlar daromadlik egri çiziği (grafik raqamlari) |
| 4 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 40 | 84.3% | ➖ | Foiz koridori va likvidlik operatsiyalari (kirill) |
| 5 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 38 | 84.2% | ➖ | Markaziy bank obligatsiyalari va depozit auksionlari (kirill) |

Eng aniq javob — "inflyatsiyaning prognoz ko'rsatkichlariga erishish uchun chorak yakunida asosiy stavka oshirilib, pul-kredit sharoitlari nisbatan qat'iylashtirildi" (2025-yil I çorak şarhi, 17-sahifa) — faqat 7-örinda. Ma'no töğri topilgan, lekin tartib ideal emas.

#### 7. Yaxşi işlamagan sörovlar (oçiq körsatilgan)

**«Maoş qanday şakllarda tölanadi?»** — **muvaffaqiyatsiz.** Iş haqi tarif stavkalari va hisoblaş şakllari bayon qilingan sahifalar (darslikning 21–27-sahifalari) top-10 da yöq. Ulardan birinçisi faqat **115-örinda**. 1-örinda statistika qöllanmasining formulalar bilan töla test sahifasi (84.5%) çiqdi. Sabab: model "maoş" sözini "iş haqi" bilan boğlamaydi. Tekşiruv: "maoş" va "iş haqi" örtasidagi kosinus öxşaşligi 0.809, "maoş" va "inflyatsiya" örtasida esa 0.811. Ya'ni model uçun "maoş" "inflyatsiya"ga "iş haqi"dan köra yaqinroq. Xuddi şu savol «Iş haqi qanday şakllarda tölanadi?» deb berilsa, top-10 ning hammasi iş haqi darsligidan böladi va 23-sahifa (tarif stavkalari jadvali) 9-örinda çiqadi (115-örin örniga).

![«Maoş» sörovi](docs/screenshots/06-search-maosh.png)

**«Mehnat unumdorligini qanday aniqlaş mumkin?»** — **zaif.** 1-örinda (87.4%) savollar röyxati: "42. Mehnatning mohiyatini yoritib bering. 43. Mehnat resurslari ...". Bunday "nazorat savollari" va "tayanç iboralar" sahifalarida köp mavzu sözlari bölgani uçun ular turli sörovlarda yuqoriga çiqadi. Belgilangan mos sahifalardan birinçisi faqat 31-örinda.

**«Korxonaning asosiy faoliyat körsatkiçlari qanday hisoblanadi?»** — top-10 dagi 6 ta natija nazorat savollari yoki tayanç iboralar röyxati. Mazmunli parçalar (investitsiya körsatkiçlari, yalpi daromad va foyda formulasi) ham bor, lekin ular orasida yöqolib ketadi.

Qolgan sörovlarning skrinşotlari: [bandlik](docs/screenshots/02-search-bandlik.png), [korxona körsatkiçlari](docs/screenshots/04-search-korxona.png), [mehnat unumdorligi](docs/screenshots/05-search-unumdorlik.png), [Markaziy bank](docs/screenshots/07-search-markaziy-bank.png), [boş sahifa](docs/screenshots/11-home.png).

### Raqamli baholaş

7 ta sörov uçun haqiqatan ham mos sahifalar PDF'larni öqib, qölda belgilandi ([docs/evaluation/gold.json](docs/evaluation/gold.json)). Söng `evaluate_search --gold` buyruği birinçi mos natijaning örnini ölçadi:

| Sörov | Birinçi mos natija örni | Top-10 dagi mos natijalar |
|---|---|---|
| Iş haqi qanday hisoblanadi? | 2 | 3 |
| Aholining bandlik darajasi qanday aniqlanadi? | 1 | 1 |
| Inflyatsiya nimani anglatadi? | 1 | 4 |
| Mehnat unumdorligini qanday aniqlaş mumkin? | 31 | 0 |
| Maoş qanday şakllarda tölanadi? | 115 | 0 |
| Ишсизлик даражаси қандай ҳисобланади? | 4 | 1 |
| Çet eldan keladigan pul ötkazmalari ... | 1 | 1 |

**MRR = 0.542** (Mean Reciprocal Rank: har bir sörov uçun 1 / birinçi mos natija örni, söng örtaçasi; 1.0 — mos sahifa har doim 1-örinda, 0.5 — masalan, har doim 2-örinda). 7 ta sörovdan 5 tasida mos sahifa top-10 da, 3 tasida 1-örinda. `make evaluate` klassik yozuvdagi nusxani ham hisobga olib 8 ta sörov böyiça MRR = 0.536 çiqaradi: nusxa ham 2-örinni beradi.

Gold sahifalar kalit sözlar böyiça qidirib, keyin sahifalarni öqib belgilangan. Şuning uçun röyxat töliq bölmasligi mumkin: aslida mos, lekin belgilanmagan sahifa "mos emas" deb hisoblanişi mumkin. Bu raqamlar sozlamalarni soliştiriş uçun işlatildi (quyida), mutlaq sifat bahosi sifatida emas.

### Parça hajmini tanlaş (tajriba)

Bir xil 7 ta hujjat har xil parça hajmi bilan qayta indekslandi va yuqoridagi baholaş işga tuşirildi:

| `CHUNK_MAX_TOKENS` / `OVERLAP` | Parçalar soni | MRR | Top-10 dagi mos natijalar (jami) |
|---|---|---|---|
| 380 / 60 | 1450 | 0.468 | 8 |
| **256 / 50** (tanlangan) | 2032 | **0.542** | 10 |
| 200 / 40 | 2569 | 0.301 | 14 |

200/40 köproq mos parça topdi, lekin ularni pastroq örinlarga qöydi (MRR ança past). Foydalanuvçi birinçi natijalarni körişini hisobga olib, 256/50 standart qilib olindi.

### Model aniqligini tanlaş (tajriba)

Xuddi şu baholaş ONNX modelining ikki nusxasida ötkazildi:

| Model fayli | Jarayon xotirasi | 713 sahifani indekslaş | MRR |
|---|---|---|---|
| **`onnx/model.onnx`** (float32, tanlangan) | ~0.6 GB | 406 s | **0.542** |
| `onnx/model_qint8_avx512_vnni.onnx` (int8) | ~0.3 GB | 277 s | 0.416 |

int8 resursni tejaydi, lekin «pul ötkazmalari» sörovida mos sahifa 1-örindan 11-öringa tuşdi. Standart — float32 (natijalari PyTorch'dagi bilan bir xil). Batafsil: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

### Öxşaşlik foizlari qanday taqsimlangan

Barça sörovlarda 1-örindagi natija **84.5–89.3%**, 10-örindagi natija **83.1–86.6%**. 100-örindagi parçalar ham taxminan 81–83% oladi. Ya'ni bu modelda mos va mos bölmagan parça orasidagi farq bir neça foiz punkti. Şuning uçun foiz natijalarni tartiblaş uçun işonçli, lekin "mos / mos emas" çegarasi sifatida işlatib bölmaydi. Masalan, muvaffaqiyatsiz «maoş» sörovining 1-natijasi (84.5%) muvaffaqiyatli «pul ötkazmalari» sörovining 1-natijasidan (84.6%) deyarli farq qilmaydi.

### Tezlik va resurslar

Ölçovlar: Intel Core i5-10210U (4 yadro / 8 oqim, noutbuk protsessori), GPU yöq, Docker.

| Körsatkiç | Oldingi versiya (PyTorch) | Hozir (ONNX Runtime) |
|---|---|---|
| Qidiruv javobi (serverda) | 1.3–2.5 s | ~20–30 ms |
| `web` xotirasi | ~1.1 GB | ~0.6 GB |
| `worker` xotirasi (indekslaş paytida) | ~1.1 GB | ~1.05 GB gaça |
| Ilova Docker image'i | 2.34 GB | 0.69 GB |
| 713 sahifani indekslaş | 2.7–3.5 daqiqa | 7–8 daqiqa |
| Qidiruv sifati (MRR) | 0.542 | 0.542 |

Avval vaqtning deyarli hammasini eng mos gapni belgilaş olardi: har qidiruvda ~70–80 gap model orqali ötkazilardi. Endi gap vektorlari indekslaşda bir marta hisoblanadi va qidiruvda model faqat sörov uçun çaqiriladi. Buning narxi — indekslaş uzoqroq. PyTorch örniga ONNX Runtime va SentencePiece işlatiladi: vektorlar bir xil, xotira va image esa ança kiçik. Batafsil: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Tizim qaysi holatlarda yaxşi işlamaydi va uni qanday yaxşilaş mumkin

Sinovlarda kuzatilgan zaif joylar va ularni yaxşilaş yöllari (batafsil: [docs/LIMITATIONS.md](docs/LIMITATIONS.md)):

| Holat | Nima böladi | Qanday yaxşilaş mumkin |
|---|---|---|
| **Sinonimlar** ("maoş" ↔ "iş haqi") | Kiçik model özbekça sinonimlarni boğlamaydi: «maoş» sörovida mos sahifa 115-örinda | Kattaroq model (`multilingual-e5-base/large`, `bge-m3`); sinonimlar luğati bilan sörovni kengaytiriş; öz hujjatlarida fine-tuning |
| **Savollar röyxati va tayanç iboralar** | Köp mavzu sözi bor bunday sahifalar turli sörovlarda yuqoriga çiqadi | Bunday bloklarni aniqlab, vaznini pasaytiriş; cross-encoder bilan qayta tartiblaş (re-ranking) |
| **Aniq atama, raqam, qisqartma** | Vektor qidiruvi aniq söz mosligini kafolatlamaydi | Hybrid qidiruv: PostgreSQL full-text yoki BM25 + vektor natijalarini birlaştiriş (RRF) |
| **Jadval, formula, grafik** | Jadval satrlari va formula belgilaridan ma'nosiz matn çiqadi; grafikdagi ma'lumot olinmaydi | `page.find_tables()` bilan jadvalni "ustun: qiymat" körinişida yoziş; formulali bloklarni filtrlaş |
| **Skanerlangan PDF** | Matn qatlami yöq: hujjat "Xatolik" holatiga tuşadi, sababi yoziladi | Tesseract OCR (`uzb`, `uzb_cyrl` til paketlari) |
| **Eski şriftlar** | Ba'zi harflar notöğri kodlangan (`å` → `e`, `š` → `q` va h.k.) | Ma'lum almaştirişlar avtomatik tuzatiladi, öqib bölmaydigan bloklar taşlab yuboriladi; qolganlari uçun OCR |
| **Foizni talqin qiliş** | Mos va mos bölmagan natija orasidagi farq bir neça punkt (≈81–89%) | Foizni ehtimollik deb emas, tartib deb tuşuniş; real sörovlar asosida çegara kalibrlaş |
| **Indekslaş tezligi** | CPU'da 713 sahifa 7–8 daqiqa (parçalar va ularning gaplari) | int8 model (~1.5 barobar tez, lekin sifat past); GPU yoki OpenVINO; bir neçta worker |
| **Autentifikatsiya yöq** | Istalgan foydalanuvçi hujjat yuklaşi va öçirişi mumkin | Içki tarmoqda işlatiş yoki reverse proxy'da Basic Auth / VPN |

## Testlar

Testlar haqiqiy PostgreSQL + pgvector bazasida işlaydi. Oddiy testlar 470 MB modelsiz işlaşi uçun soxta (deterministik) embedding modelidan foydalanadi. Haqiqiy model bilan integratsiya testlari alohida yoqiladi.

```bash
make test                                   # Docker içida: unit testlar (model testlarisiz)
RUN_MODEL_TESTS=1 uv run pytest             # lokal: haqiqiy model bilan, PostgreSQL kerak
uv run ruff check . && uv run ruff format --check .
```

Oxirgi işga tuşiriş natijasi (Docker, haqiqiy model bilan: `docker compose --profile test run --rm --build -e RUN_MODEL_TESTS=1 test`):

```
149 passed in 8.24s
```

Ruff: `All checks passed!`, `62 files already formatted`.

Testlar nimalarni qamraydi: yuklaş va tekşiriş (kengaytma, MIME, `%PDF` imzosi, hajm, sahifalar soni, dublikat), PDF'dan matn ajratiş va tozalaş, chunking, embedding prefikslari, SentencePiece tokenlaş, mean pooling va normallaştiriş, navbat va indekslaş holatlari, öçiriş va qayta indekslaş, qidiruv tartibi va top-10, öxşaşlik foizi aynan kosinus öxşaşligiga tengligi, kirill, yangi alifbo va eski şrift tuzatişlari, gaplarni modelsiz belgilaş, model almaşganda qayta indekslaş. Batafsil: [docs/TESTING.md](docs/TESTING.md).

## Hujjatlar

| Hujjat | Mazmuni |
|---|---|
| [docs/CODE_WALKTHROUGH.md](docs/CODE_WALKTHROUGH.md) | Kod qanday işlaydi: fayllar, sörov va hujjatning kod içidagi yöli |
| [docs/FAQ.md](docs/FAQ.md) | Savol-javoblar: nima uçun aynan şunday qilingan |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Komponentlar, ma'lumotlar oqimi, hujjat hayot sikli, ma'lumotlar bazasi |
| [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md) | Har bir texnik qaror: sabab, muqobillar, murosalar |
| [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md) | Matn ajratiş, chunking, embedding, kosinus öxşaşligi |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Örnatiş, sozlaş, zaxira nusxa, muammolarni hal qiliş |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | Çeklovlar va yaxşilaş yöllari |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | Tezlik va resurslar: ölçovlar, optimallaştirişlar va ularning narxi |
| [docs/TESTING.md](docs/TESTING.md) | Test arxitekturasi va işga tuşiriş |

## Litsenziya

MIT — [LICENSE](LICENSE). Işlatilgan kutubxona va modellar: Django (BSD), pgvector (PostgreSQL License), PyMuPDF (AGPL-3.0), ONNX Runtime (MIT), SentencePiece (Apache-2.0), `multilingual-e5-small` (MIT), HTMX (0BSD).
