# O'zbekcha PDF hujjatlar bo'yicha semantik qidiruv

O'zbek tilidagi PDF kitob, qo'llanma va hujjatlar ichidan **ma'no bo'yicha** qidiruvchi, o'z serveringizda ishlaydigan veb-ilova. Foydalanuvchi so'z, ibora yoki to'liq gap yozadi. Tizim matnda aynan shu so'zlar bo'lmasa ham, mazmunan eng yaqin 10 ta parchani hujjat nomi, sahifa raqami va o'xshashlik foizi bilan ko'rsatadi.

> Masalan, kirill yozuvidagi **«Ишсизлик даражаси қандай ҳисобланади?»** so'rovi lotin yozuvidagi darslikdan ishsizlik me'yori formulasini topadi, **«Kreditlar narxlarga qanday ta'sir qiladi?»** so'rovi esa "inflyatsiya" so'zi yozilmagan bo'lsa ham kreditlar va inflyatsiya haqidagi tadqiqot sahifalarini chiqaradi. Real natijalar: [Sinov natijalari](#sinov-natijalari).

![Qidiruv natijalari](docs/screenshots/01-search-ish-haqi.png)

<!-- TOC -->
- [Asosiy imkoniyatlar](#asosiy-imkoniyatlar)
- [Ishga tushirish](#ishga-tushirish)
- [Foydalanish](#foydalanish)
- [Tanlangan yondashuv va sabablari](#tanlangan-yondashuv-va-sabablari)
- [O'xshashlik foizi qanday hisoblanadi](#oxshashlik-foizi-qanday-hisoblanadi)
- [Sinov natijalari](#sinov-natijalari)
- [Tizim qaysi holatlarda yaxshi ishlamaydi va uni qanday yaxshilash mumkin](#tizim-qaysi-holatlarda-yaxshi-ishlamaydi-va-uni-qanday-yaxshilash-mumkin)
- [Testlar](#testlar)
- [Hujjatlar](#hujjatlar)
<!-- /TOC -->

## Asosiy imkoniyatlar

**Hujjatlar**
- Bir vaqtning o'zida bir nechta PDF yuklash (fayl kengaytmasi, MIME turi, `%PDF` imzosi, hajm va sahifalar soni tekshiriladi).
- SHA-256 orqali dublikatlarni aniqlash: bir xil fayl boshqa nom bilan yuklansa ham qayta qo'shilmaydi.
- Hujjatlar ro'yxati: fayl nomi, hajmi, sahifalar soni, yuklangan sana va holati (*Kutilmoqda → Matn ajratilmoqda → Indekslanmoqda → Qidiruvga tayyor* yoki *Xatolik*). Holat va indekslash foizi sahifani yangilamasdan, avtomatik yangilanadi.
- Hujjatni o'chirish (barcha parchalari va vektorlari bilan birga) va qayta indekslash.
- Tushunarli xato xabarlari: buzilgan PDF, parolli PDF, matnsiz (skanerlangan) PDF va boshqalar.

**Qidiruv**
- Sahifa markazidagi katta qidiruv maydoni; natijalar sahifani qayta yuklamasdan chiqadi (HTMX), URL esa ulashish mumkin bo'lgan holda yangilanadi (`/?q=...`).
- Eng yaqin 10 ta natija o'xshashlik kamayish tartibida: fayl nomi, **sahifa raqami**, matn parchasi, **o'xshashlik foizi**.
- Parcha ichida so'rovga ma'no jihatidan eng yaqin gap ajratib ko'rsatiladi (kalit so'z bo'yicha emas, o'sha model yordamida).
- "PDF'da N-sahifani ochish" tugmasi PDF'ni brauzerda aynan shu sahifada ochadi.
- Bitta sahifaning ustma-ust tushgan parchalari takror ko'rsatilmaydi.
- Lotin va kirill yozuvi: kirillcha hujjatni lotincha so'rov bilan topish mumkin (va aksincha). `oʻ`, `o‘`, `o'` kabi turli apostroflar bir xil hisoblanadi.

**Infratuzilma**
- Pullik API yo'q: `intfloat/multilingual-e5-small` modeli serverning o'zida (CPU'da; GPU bo'lsa avtomatik) ishlaydi.
- PostgreSQL + pgvector: hujjatlar, parchalar va vektorlar bitta bazada.
- Docker Compose va Makefile: lokal ishga tushirish `make up`, production (Caddy + avtomatik HTTPS) `make prod DOMAIN=...` — boshqa hech narsa o'rnatish shart emas.
- Serverdagi papkadan ko'p PDF'ni bir buyruq bilan import qilish (`import_pdfs`) va qidiruv sifatini baholash buyrug'i (`evaluate_search`).

## Arxitektura

```mermaid
flowchart LR
    B[Brauzer] -->|HTTP lokal| W[web: Django + Gunicorn]
    B -.->|HTTPS production| C[caddy] -.-> W
    W --> DB[(PostgreSQL + pgvector)]
    K[worker: run_indexer] --> DB
    W --> F[(PDF fayllar)]
    K --> F
    W -.-> M[(e5 modeli keshi)]
    K -.-> M
```

1. **Yuklash.** `web` faylni tekshiradi, tasodifiy nom bilan saqlaydi va `Kutilmoqda` holatida bazaga yozadi.
2. **Indekslash.** `worker` navbatdagi hujjatni oladi (`SELECT ... FOR UPDATE SKIP LOCKED`). So'ng PyMuPDF bilan sahifama-sahifa matn ajratadi, tozalaydi, ~256 tokenlik ustma-ust parchalarga bo'ladi, har bir parchani `passage:` prefiksi bilan vektorga aylantiradi va hammasini bitta tranzaksiyada pgvector'ga yozadi.
3. **Qidiruv.** So'rov `query:` prefiksi bilan vektorga aylantiriladi. PostgreSQL kosinus masofasi bo'yicha eng yaqin parchalarni qaytaradi, takrorlar olib tashlanadi va top 10 ko'rsatiladi.

Batafsil: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Qatlam | Texnologiya |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Gunicorn |
| Frontend | Django Templates, HTMX 2, oddiy CSS (framework'siz) |
| Ma'lumotlar bazasi | PostgreSQL 17 + pgvector 0.8 |
| PDF | PyMuPDF |
| Embedding | sentence-transformers, PyTorch (CPU), `intfloat/multilingual-e5-small` |
| Infratuzilma | Docker, Docker Compose |
| Sifat | pytest, pytest-django, Ruff |

## Ishga tushirish

### Talablar

- Linux server, **Docker** va **Docker Compose v2.24+** (`docker compose version`), `make` (Debian/Ubuntu: `sudo apt install make`).
- Kamida 4 GB RAM (web va worker jarayonlarining har biri modelni yuklaydi: ~0.7–1.1 GB) va 6 GB bo'sh disk.
- Birinchi ishga tushishda internet (Docker image'lari va ~470 MB model yuklanadi). Keyin internet shart emas.

Python, PostgreSQL yoki pgvector'ni qo'lda o'rnatish **kerak emas**.

### Lokal ishga tushirish: bitta buyruq

```bash
git clone https://github.com/Matnazar-Matnazarov/uzbek-semantic-search.git
cd uzbek-semantic-search
make up
```

`make up` quyidagilarni bajaradi:
1. `.env` faylini `.env.example` asosida yaratadi va `DJANGO_SECRET_KEY` hamda `POSTGRES_PASSWORD` ga tasodifiy qiymat yozadi (mavjud `.env` dagi qiymatlarga tegmaydi);
2. Docker image'ni yig'adi, PostgreSQL + pgvector'ni ko'taradi, migratsiyalarni bajaradi va modelni `hf_cache` volume'iga yuklaydi;
3. `web` va `worker` servislarini ishga tushiradi, `web` tayyor bo'lguncha kutadi va manzilni chiqaradi: **http://localhost:8000**.

Birinchi ishga tushish internet tezligiga qarab bir necha daqiqa davom etadi (model ~470 MB). Keyingi ishga tushishlar bir necha soniya oladi.

`make` bo'lmasa:

```bash
cp .env.example .env          # DJANGO_SECRET_KEY va POSTGRES_PASSWORD ni o'zgartiring
docker compose up -d --build
```

### Production: Caddy va avtomatik HTTPS

Serverda domen bor bo'lsa (DNS `A` yozuvi serverga qaragan, 80 va 443 portlar ochiq):

```bash
make prod DOMAIN=search.example.uz
```

Bu buyruq `.env` ni production uchun sozlaydi (`SITE_ADDRESS`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS=1`) va ilovani [Caddy](https://caddyserver.com/) orqasida ishga tushiradi:

- Caddy Let's Encrypt sertifikatini o'zi oladi va yangilab turadi, HTTP'ni HTTPS'ga yo'naltiradi, javoblarni siqadi (`zstd`/`gzip`);
- Django konteynerining porti tashqariga ochilmaydi: barcha so'rovlar faqat Caddy orqali keladi;
- yuklanadigan so'rov hajmi `MAX_REQUEST_BODY` (standart 520 MB: 10 ta × 50 MB PDF) bilan cheklanadi.

Domen bo'lmasa, `make prod` Caddy'ni 80-portda oddiy HTTP bilan ishga tushiradi (`http://<server-ip>`). Tanlangan rejim `.env` dagi `COMPOSE_FILE` ga yoziladi, shuning uchun keyingi `make` va `docker compose` buyruqlari shu rejimda ishlaydi. Lokal rejimga qaytish: `make up`.

### Make buyruqlari

| Buyruq | Vazifasi |
|---|---|
| `make up` | Lokal ishga tushirish (http://localhost:8000) |
| `make prod [DOMAIN=...]` | Production: Caddy + ilova, domen bo'lsa HTTPS |
| `make down` | To'xtatish (baza, PDF va model saqlanib qoladi) |
| `make ps`, `make logs [S=worker]` | Holat va loglar |
| `make import [PDF_DIR=./data/pdfs]` | Serverdagi papkadan barcha PDF'larni import qilish |
| `make evaluate` | Qidiruv sifatini baholash (`docs/evaluation/`) |
| `make test` | Testlarni Docker ichida ishga tushirish |
| `make backup` | Baza va PDF fayllar zaxira nusxasi (`./backups/`) |
| `make update` | `git pull` va joriy rejimda qayta ishga tushirish |
| `make shell`, `make dbshell` | Django shell va `psql` |
| `make clean` | Konteynerlar va **barcha ma'lumotlarni** o'chirish (tasdiq so'raladi) |

`make` buyrug'ining o'zi to'liq ro'yxatni chiqaradi. Server sozlamalari, zaxira nusxadan tiklash va muammolarni hal qilish: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

### Sozlamalar

Barcha sozlamalar `.env` faylida. Eng muhimlari:

| O'zgaruvchi | Standart | Izoh |
|---|---|---|
| `DJANGO_SECRET_KEY` | — | Majburiy; `make up`/`make prod` avtomatik yaratadi |
| `DJANGO_ALLOWED_HOSTS` | `*` | Server domeni/IP manzili |
| `APP_PORT` | `8000` | Lokal rejimdagi port |
| `SITE_ADDRESS` | `:80` | Production: `:80` (HTTP) yoki domen (avtomatik HTTPS) |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | Hugging Face modeli (384 o'lchamli) |
| `EMBEDDING_DEVICE` | `auto` | `cpu` / `cuda` / `auto` |
| `CHUNK_MAX_TOKENS` / `CHUNK_OVERLAP_TOKENS` | `256` / `50` | Parcha uzunligi va ustma-ust qismi (tajriba bilan tanlangan) |
| `SEARCH_HIGHLIGHT_SENTENCES` | `1` | Eng mos gapni ajratib ko'rsatish (`0` — tezroq javob) |
| `MAX_UPLOAD_SIZE_MB` | `50` | Bitta PDF hajmi chegarasi |

## Foydalanish

1. **Hujjatlarim** sahifasiga o'ting va bir yoki bir nechta PDF tanlab **Yuklash** tugmasini bosing.
2. Jadvalda holat *Kutilmoqda → Matn ajratilmoqda → Indekslanmoqda (N%) → Qidiruvga tayyor* bo'lib o'zgaradi.
3. **Qidiruv** sahifasida savolingizni yozing, masalan: *«Mehnat unumdorligini qanday aniqlash mumkin?»*.
4. Natijada hujjat nomi, sahifa raqami, o'xshashlik foizi va parcha ko'rinadi. Sariq rang bilan so'rovga eng yaqin gap belgilangan. **PDF'da N-sahifani ochish** tugmasi asl hujjatni kerakli sahifada ochadi.

![Hujjatlar sahifasi](docs/screenshots/00-documents.png)

## Tanlangan yondashuv va sabablari

**Semantik (vektor) qidiruv.** Kalit so'z qidiruvi "ish haqi" va "mehnat haqi" yoki "maosh"ni bog'lay olmaydi. Shuning uchun har bir matn parchasi neyron tarmoq yordamida 384 o'lchamli vektorga aylantiriladi. Ma'nosi yaqin matnlarning vektorlari ham bir-biriga yaqin bo'ladi. So'rov ham xuddi shunday vektorga aylantiriladi va unga eng yaqin parcha vektorlari qidiriladi. Ilovada kalit so'z bo'yicha "aldash" yo'q: natijalar faqat vektorlar yaqinligi bo'yicha tartiblanadi.

**Model: `intfloat/multilingual-e5-small`.**
- Ko'p tilli (o'zbek tili ham bor), aynan qidiruv vazifasi ("so'rov → parcha") uchun o'qitilgan;
- kichik (~470 MB): CPU'da ishlaydi va GPU talab qilmaydi;
- MIT litsenziyasi, lokal ishlaydi, API kalit kerak emas, hujjatlar serverdan tashqariga chiqmaydi.
- E5 qoidasiga ko'ra parchalar `passage: ...`, so'rovlar `query: ...` prefiksi bilan kodlanadi.

Kattaroq modellar (`multilingual-e5-base/large`, `bge-m3`) aniqroq, lekin CPU'da bir necha barobar sekin. Model `.env` orqali almashtiriladi.

**Chunking.** Model 512 tokendan keyingi matnni kesib tashlaydi, shuning uchun butun sahifa yoki kitob bitta vektor bo'la olmaydi. Har bir sahifa gaplar chegarasida ~256 tokenlik parchalarga bo'linadi (tokenlar modelning o'z tokenizatori bilan sanaladi). Bu qiymat real hujjatlarda 200, 256 va 380 tokenni solishtirib tanlangan (natijalar quyida). Qo'shni parchalar ~50 token (1–2 gap) bilan ustma-ust tushadi, shunda chegarada bo'lingan fikr yo'qolmaydi. Parcha hech qachon ikki sahifani aralashtirmaydi, shuning uchun har bir natijaning aniq sahifa raqami bor.

**PostgreSQL + pgvector.** Vektorlar hujjatlar bilan bitta bazada: o'chirishda parchalar `CASCADE` bilan yo'qoladi, qayta indekslash bitta tranzaksiyada bajariladi, zaxira nusxa bitta `pg_dump`. Bir necha ming parcha uchun aniq (exact) qidiruv millisekundlarda bajariladi, shuning uchun taxminiy ANN indeks (HNSW) ataylab qo'yilmagan.

**Fon jarayoni Celery'siz.** Indekslash web so'rovni bloklamasligi kerak, lekin 6–7 ta hujjat uchun Redis + Celery ortiqcha. `worker` servisi bazaning o'zini navbat sifatida ishlatadi (`SELECT ... FOR UPDATE SKIP LOCKED`): navbat va hujjat holati hech qachon bir-biridan ajralib qolmaydi va takroriy indekslash bo'lmaydi.

**Matnni tayyorlash.** Apostroflar birxillashtiriladi (`oʻ`/`o‘`/`o’` → `o'`). O'zbek kirill matni embedding uchun lotinga o'giriladi. Har sahifada takrorlanuvchi sarlavhalar, sahifa raqamlari va mundarija nuqtalari olib tashlanadi. Eski shriftlar buzgan harflar tuzatiladi (`måhnat` → `mehnat`), o'qib bo'lmaydigan bloklar esa indeksga kiritilmaydi.

Har bir qarorning muqobillari va murosalari: [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md). Algoritm bosqichma-bosqich: [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md).

## O'xshashlik foizi qanday hisoblanadi

So'rov vektori **q** va parcha vektori **p** orasidagi **kosinus o'xshashligi**:

$$
\cos(\mathbf{q}, \mathbf{p}) = \frac{\mathbf{q} \cdot \mathbf{p}}{\lVert \mathbf{q} \rVert \, \lVert \mathbf{p} \rVert}
$$

Vektorlar uzunligi 1 ga normallangani uchun bu oddiy skalyar ko'paytma: $\cos(\mathbf{q}, \mathbf{p}) = \sum_i q_i p_i$. PostgreSQL'da pgvector'ning `<=>` operatori kosinus **masofasini** ($1 - \cos$) qaytaradi. Ilova esa quyidagini ko'rsatadi:

$$
\text{O'xshashlik foizi} = (1 - \text{masofa}) \times 100 = \cos(\mathbf{q}, \mathbf{p}) \times 100
$$

**Misol** (3 o'lchamli soddalashtirilgan vektorlar): q = (0.6, 0.8, 0), p₁ = (0.8, 0.6, 0), p₂ = (0, 0.6, 0.8).
cos(q, p₁) = 0.48 + 0.48 = 0.96 → **96.0%**; cos(q, p₂) = 0.48 → **48.0%**. Demak, p₁ birinchi o'rinda.

**Muhim:**
- Foizga hech qanday sun'iy masshtablash yoki "kuchaytirish" qo'llanmaydi: bu bazadagi kosinus o'xshashligining aynan o'zi (test bilan tekshirilgan).
- Bu **ehtimollik emas** va "javob 85% to'g'ri" degani emas. E5 modellarida ballar tor oraliqda to'planadi (quyidagi real natijalarga qarang), shuning uchun bitta so'rov natijalarining **tartibi va o'zaro farqi** mutlaq qiymatdan muhimroq.

To'liq tushuntirish: [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md#7-kosinus-oxshashligi-va-foiz).

## Sinov natijalari

Quyidagi natijalarning barchasi real hujjatlar va ilovaning o'zida olingan. Hech bir natija qo'lda tahrir qilinmagan. Barcha 10 ta so'rovning to'liq top-10 jadvali: [docs/evaluation/results.md](docs/evaluation/results.md).

### Sinovda ishlatilgan hujjatlar

Ochiq manbalardan olingan 7 ta o'zbekcha PDF, jami **713 sahifa**, indeksda **2032 parcha**. PDF fayllar repozitoriyga qo'shilmagan (mualliflik huquqi). Ularni quyidagi havolalardan yuklab olib, "Hujjatlarim" sahifasi yoki `import_pdfs` buyrug'i orqali qo'shish mumkin.

| Ilovadagi fayl nomi | Sahifa | Yozuv | Hujjat | Manba |
|---|---|---|---|---|
| `cbu_kreditlar_va_inflyatsiya.pdf` | 15 | lotin | Markaziy bank: "Iqtisodiyotga ajratilayotgan kreditlar muddatlari va ularning inflyatsiyaga ta'siri" (2025) | [cbu.uz](https://cbu.uz/upload/iblock/9b6/j7ghs32v9ixhiuaeaphqh21hvr12fota/Kreditlar-va-inflyatsiya.pdf) |
| `cbu_pul_kredit_sharhi_2025_q1.pdf` | 55 | lotin | Markaziy bank: Pul-kredit siyosati sharhi, 2025-yil I chorak | [cbu.uz](https://cbu.uz/upload/medialibrary/d3e/rexh1clyf67zfiogbaeoksc524qrhb0p/Pul_kredit-siyosati-sharhi-_-I-chorak.pdf) |
| `cbu_pul_kredit_sharhi_2021_q2_kirill.pdf` | 55 | **kirill** | Markaziy bank: Pul-kredit siyosati sharhi, 2021-yil II chorak | [cbu.uz](https://cbu.uz/upload/iblock/4cf/2021-yil-II-chorak-_-Pul_kredit-siyesati-sharhi.pdf) |
| `sies_savdoda_ish_haqi.pdf` | 195 | lotin | B. A. Abdukarimov, "Ichki savdo iqtisodiyoti", darslik (2008) | [kitob.sies.uz](http://kitob.sies.uz/frontend/web/kitob/kitob_005fd09a1e60ebf.pdf) |
| `sies_statistika.pdf` | 272 | lotin | A. H. Ayubjonov, B. Sh. Akbarova, "Xalqaro statistika", o'quv qo'llanma (2019) | [kitob.sies.uz](http://kitob.sies.uz/frontend/web/kitob/kitob_0061440c466f71e.pdf) |
| `ziyouz_iqtisodiyot_asoslari.pdf` | 104 | lotin | M. Mahkamova va boshq., "Iqtisodiyot asoslari", darslik | [ziyouz.com](https://www.ziyouz.com/books/kollej_va_otm_darsliklari/iqtisodiyot/Iqtisodiyot%20asoslari%20(M.Mahkamova,%20I.Masteyeva,%20N.Yuldasheva).pdf) |
| `kokandsu_iqtisodiyot_nazariyasi_dasturi.pdf` | 17 | lotin | Qo'qon davlat universiteti: "Iqtisodiyot nazariyasi" fanining o'quv dasturi (2025) | [kokandsu.uz](https://kokandsu.uz/files/science_programs/1766484267_uz_IQTISODIYoT%20NAZARIYaSI.pdf) |

Hujjatlar ataylab har xil: tahliliy hisobot, darslik, o'quv dasturi; zamonaviy va eski (2008) shriftlar; lotin va kirill yozuvi; jadval va formulalarga boy sahifalar. Indekslangan holat yuqoridagi "Hujjatlar sahifasi" skrinshotida.

### So'rovlar va natijalar

Jadvallarda top-5 natija ko'rsatilgan. "Baho" ustunida natijani PDF'ning o'sha sahifasini o'qib, qo'lda bergan bahoyim: ✅ — savolga bevosita javob beradi, ➖ — mavzuga yaqin, lekin javob emas, ❌ — mos emas.

#### 1. «Ish haqi qanday hisoblanadi?»

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | sies_savdoda_ish_haqi.pdf | 11 | 89.3% | ➖ | Nominal va real ish haqi farqi tushuntiriladi |
| 2 | sies_savdoda_ish_haqi.pdf | 48 | 88.5% | ✅ | Ish haqi fondini statistik-tajribaviy usulda aniqlash |
| 3 | sies_savdoda_ish_haqi.pdf | 44 | 88.3% | ➖ | O'rtacha ish haqi ko'rsatkichlari jadvali |
| 4 | sies_savdoda_ish_haqi.pdf | 12 | 88.2% | ➖ | Ish haqining funksiyalari |
| 5 | sies_savdoda_ish_haqi.pdf | 7 | 88.0% | ➖ | Mehnat haqi shakli va tizimlari qayerda belgilanishi |

Top-10 ning 9 tasi ish haqi haqidagi darslikdan. Ish haqi qanday hisoblanishini bevosita tushuntiruvchi sahifalardan uchtasi (48, 15, 14) top-10 da: 2-, 6- va 8-o'rinlarda.

![«Ish haqi qanday hisoblanadi?»](docs/screenshots/01-search-ish-haqi.png)

#### 2. «Inflyatsiya nimani anglatadi?»

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 88.0% | ✅ | "15.1. Inflyatsiya, uning o'lchamlari..." — inflyatsiyaning ta'rifi |
| 2 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 51 | 87.5% | ✅ | **Kirill** yozuvidagi atamalar lug'ati: "Инерцион инфляция – ...", "Инфляцион кутилмалар – ..." |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 24 | 87.0% | ✅ | "Inflyatsiyaning asosiy xususiyatlari tahlili" |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 85.9% | ✅ | Inflyatsiya turlari (yo'rg'alovchi, giperinflyatsiya) |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.7% | ➖ | Inflyatsiyaga qarshi siyosat choralari |

Eng yaxshi natija: lotincha so'rov kirillcha hujjatdagi ta'riflarni ham topdi.

![«Inflyatsiya nimani anglatadi?»](docs/screenshots/03-search-inflyatsiya.png)

#### 3. «Ишсизлик даражаси қандай ҳисобланади?» (kirill yozuvidagi so'rov)

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 94 | 87.5% | ➖ | Ishsizlikning oqibatlari (lotin yozuvida) |
| 2 | sies_savdoda_ish_haqi.pdf | 14 | 86.8% | ❌ | Ish haqi siyosati |
| 3 | sies_statistika.pdf | 92 | 86.5% | ➖ | "Aholining ish bilan ta'minlanish darajasi" ko'rsatkichlar ro'yxatida |
| 4 | ziyouz_iqtisodiyot_asoslari.pdf | 71 | 86.5% | ✅ | Ishsizlik me'yori formulasi: ishsizlar soni / ish kuchi × 100% |
| 5 | sies_savdoda_ish_haqi.pdf | 48 | 86.3% | ❌ | Ish haqi fondi |

Kirillcha so'rov lotincha hujjatdagi aniq formulani 4-o'rinda topdi. Lekin top-10 ga "ish haqi" haqidagi parchalar ham aralashgan: model "ishsizlik" va "ish haqi"ni yaqin deb hisoblaydi.

![Kirillcha so'rov](docs/screenshots/09-search-kirill.png)

#### 4. «Kreditlar narxlarga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | cbu_kreditlar_va_inflyatsiya.pdf | 12 | 86.6% | ✅ | Oyma-oy kreditlar o'sishi va inflyatsiya bog'liqligi |
| 2 | cbu_pul_kredit_sharhi_2025_q1.pdf | 54 | 86.5% | ➖ | Yalpi talab omillari (davlat xarajatlari, budjet taqchilligi) |
| 3 | cbu_kreditlar_va_inflyatsiya.pdf | 3 | 86.3% | ✅ | Qisqa muddatli kreditlar yuqori inflyatsiyaga olib kelishi |
| 4 | cbu_kreditlar_va_inflyatsiya.pdf | 10 | 86.1% | ✅ | Kreditlarning inflyatsiyaga ta'siri va kechikishi (lag) testi |
| 5 | cbu_kreditlar_va_inflyatsiya.pdf | 13 | 86.1% | ✅ | Kredit turlari bo'yicha inflyatsiyaga ta'sir natijalari |

So'rovda "inflyatsiya" so'zi yo'q ("narxlar" deyilgan), lekin natijalarning aksariyati aynan shu mavzudagi tadqiqotdan.

![«Kreditlar narxlarga qanday ta'sir qiladi?»](docs/screenshots/08-search-kreditlar.png)

#### 5. «Chet eldan keladigan pul o'tkazmalari aholi daromadiga qanday ta'sir qiladi?»

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | cbu_pul_kredit_sharhi_2025_q1.pdf | 30 | 84.6% | ✅ | "Pul o'tkazmalarining ijobiy dinamikasi ... aholining umumiy real daromadlarining oshishiga xizmat qilib..." |
| 2 | sies_statistika.pdf | 169 | 84.2% | ❌ | Valuta kursi va kompaniya foydasi misoli |
| 3 | ziyouz_iqtisodiyot_asoslari.pdf | 36 | 84.2% | ❌ | Pul va tovar oqimlari (umumiy nazariya) |
| 4 | sies_savdoda_ish_haqi.pdf | 117 | 83.9% | ❌ | Foyda elastikligi formulasi |
| 5 | ziyouz_iqtisodiyot_asoslari.pdf | 93 | 83.8% | ❌ | Inflyatsiya ta'rifi |

Kerakli gap (diagramma izohlari orasida joylashgan) 1-o'rinda va ajratib ko'rsatilgan. Qolgan natijalar zaif: bu mavzu indeksda faqat bir necha sahifada bor.

![«Pul o'tkazmalari»](docs/screenshots/10-search-pul-otkazmalari.png)

#### 6. «Markaziy bank narxlar o'sishini qanday jilovlaydi?»

| # | Hujjat | Sahifa | O'xshashlik | Baho | Nega |
|---|---|---|---|---|---|
| 1 | ziyouz_iqtisodiyot_asoslari.pdf | 95 | 85.1% | ➖ | Markaziy bankning vazifalari (milliy valuta mo'tadilligi) |
| 2 | ziyouz_iqtisodiyot_asoslari.pdf | 81 | 84.9% | ➖ | Markaziy bankning banklarga ta'sir qilish usullari |
| 3 | cbu_pul_kredit_sharhi_2025_q1.pdf | 48 | 84.6% | ❌ | Qimmatli qog'ozlar daromadlik egri chizig'i (grafik raqamlari) |
| 4 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 40 | 84.3% | ➖ | Foiz koridori va likvidlik operatsiyalari (kirill) |
| 5 | cbu_pul_kredit_sharhi_2021_q2_kirill.pdf | 38 | 84.2% | ➖ | Markaziy bank obligatsiyalari va depozit auksionlari (kirill) |

Eng aniq javob — "inflyatsiyaning prognoz ko'rsatkichlariga erishish uchun chorak yakunida asosiy stavka oshirilib, pul-kredit sharoitlari nisbatan qat'iylashtirildi" (2025-yil I chorak sharhi, 17-sahifa) — faqat 7-o'rinda. Ma'no to'g'ri topilgan, lekin tartib ideal emas.

#### 7. Yaxshi ishlamagan so'rovlar (ochiq ko'rsatilgan)

**«Maosh qanday shakllarda to'lanadi?»** — **muvaffaqiyatsiz.** Ish haqi tarif stavkalari va hisoblash shakllari bayon qilingan sahifalar (darslikning 21–27-sahifalari) top-10 da yo'q. Ulardan birinchisi faqat **115-o'rinda**. 1-o'rinda statistika qo'llanmasining formulalar bilan to'la test sahifasi (84.5%) chiqdi. Sabab: model "maosh" so'zini "ish haqi" bilan bog'lamaydi. Tekshiruv: "maosh" va "ish haqi" o'rtasidagi kosinus o'xshashligi 0.809, "maosh" va "inflyatsiya" o'rtasida esa 0.811. Ya'ni model uchun "maosh" "inflyatsiya"ga "ish haqi"dan ko'ra yaqinroq. Xuddi shu savol «Ish haqi qanday shakllarda to'lanadi?» deb berilsa, top-10 ning hammasi ish haqi darsligidan bo'ladi va 23-sahifa (tarif stavkalari jadvali) 9-o'rinda chiqadi (115-o'rin o'rniga).

![«Maosh» so'rovi](docs/screenshots/06-search-maosh.png)

**«Mehnat unumdorligini qanday aniqlash mumkin?»** — **zaif.** 1-o'rinda (87.4%) savollar ro'yxati: "42. Mehnatning mohiyatini yoritib bering. 43. Mehnat resurslari ...". Bunday "nazorat savollari" va "tayanch iboralar" sahifalarida ko'p mavzu so'zlari bo'lgani uchun ular turli so'rovlarda yuqoriga chiqadi. Belgilangan mos sahifalardan birinchisi faqat 31-o'rinda.

**«Korxonaning asosiy faoliyat ko'rsatkichlari qanday hisoblanadi?»** — top-10 dagi 6 ta natija nazorat savollari yoki tayanch iboralar ro'yxati. Mazmunli parchalar (investitsiya ko'rsatkichlari, yalpi daromad va foyda formulasi) ham bor, lekin ular orasida yo'qolib ketadi.

Qolgan so'rovlarning skrinshotlari: [bandlik](docs/screenshots/02-search-bandlik.png), [korxona ko'rsatkichlari](docs/screenshots/04-search-korxona.png), [mehnat unumdorligi](docs/screenshots/05-search-unumdorlik.png), [Markaziy bank](docs/screenshots/07-search-markaziy-bank.png), [bosh sahifa](docs/screenshots/11-home.png).

### Raqamli baholash

7 ta so'rov uchun haqiqatan ham mos sahifalar PDF'larni o'qib, qo'lda belgilandi ([docs/evaluation/gold.json](docs/evaluation/gold.json)). So'ng `evaluate_search --gold` buyrug'i birinchi mos natijaning o'rnini o'lchadi:

| So'rov | Birinchi mos natija o'rni | Top-10 dagi mos natijalar |
|---|---|---|
| Ish haqi qanday hisoblanadi? | 2 | 3 |
| Aholining bandlik darajasi qanday aniqlanadi? | 1 | 1 |
| Inflyatsiya nimani anglatadi? | 1 | 4 |
| Mehnat unumdorligini qanday aniqlash mumkin? | 31 | 0 |
| Maosh qanday shakllarda to'lanadi? | 115 | 0 |
| Ишсизлик даражаси қандай ҳисобланади? | 4 | 1 |
| Chet eldan keladigan pul o'tkazmalari ... | 1 | 1 |

**MRR = 0.542** (Mean Reciprocal Rank: har bir so'rov uchun 1 / birinchi mos natija o'rni, so'ng o'rtachasi; 1.0 — mos sahifa har doim 1-o'rinda, 0.5 — masalan, har doim 2-o'rinda). 7 ta so'rovdan 5 tasida mos sahifa top-10 da, 3 tasida 1-o'rinda.

Gold sahifalar kalit so'zlar bo'yicha qidirib, keyin sahifalarni o'qib belgilangan. Shuning uchun ro'yxat to'liq bo'lmasligi mumkin: aslida mos, lekin belgilanmagan sahifa "mos emas" deb hisoblanishi mumkin. Bu raqamlar sozlamalarni solishtirish uchun ishlatildi (quyida), mutlaq sifat bahosi sifatida emas.

### Parcha hajmini tanlash (tajriba)

Bir xil 7 ta hujjat har xil parcha hajmi bilan qayta indekslandi va yuqoridagi baholash ishga tushirildi:

| `CHUNK_MAX_TOKENS` / `OVERLAP` | Parchalar soni | MRR | Top-10 dagi mos natijalar (jami) |
|---|---|---|---|
| 380 / 60 | 1450 | 0.468 | 8 |
| **256 / 50** (tanlangan) | 2032 | **0.542** | 10 |
| 200 / 40 | 2569 | 0.301 | 14 |

200/40 ko'proq mos parcha topdi, lekin ularni pastroq o'rinlarga qo'ydi (MRR ancha past). Foydalanuvchi birinchi natijalarni ko'rishini hisobga olib, 256/50 standart qilib olindi.

### O'xshashlik foizlari qanday taqsimlangan

Barcha so'rovlarda 1-o'rindagi natija **84.5–89.3%**, 10-o'rindagi natija **83.1–86.6%**. 100-o'rindagi parchalar ham taxminan 81–83% oladi. Ya'ni bu modelda mos va mos bo'lmagan parcha orasidagi farq bir necha foiz punkti. Shuning uchun foiz natijalarni tartiblash uchun ishonchli, lekin "mos / mos emas" chegarasi sifatida ishlatib bo'lmaydi. Masalan, muvaffaqiyatsiz «maosh» so'rovining 1-natijasi (84.5%) muvaffaqiyatli «pul o'tkazmalari» so'rovining 1-natijasidan (84.6%) deyarli farq qilmaydi.

### Tezlik

O'lchovlar: Intel Core i5-10210U (4 yadro / 8 oqim, noutbuk protsessori), 30 GB RAM, GPU yo'q.

| Amal | Vaqt |
|---|---|
| Model yuklanishi (jarayon ishga tushganda bir marta) | ~2.3 s |
| 713 sahifani indekslash (matn ajratish + 2032 parcha embedding) | 2.7–3.5 daqiqa |
| Qidiruvning o'zi: so'rov embedding + pgvector qidiruvi (2032 parcha) | ~25 ms |
| Interfeysdagi to'liq so'rov (eng mos gapni ajratib ko'rsatish bilan) | 1.3–2.5 s |
| Web jarayoni xotirasi (model bilan) | ~1.1 GB |

Vaqtning asosiy qismini eng mos gapni ajratib ko'rsatish oladi: 10 ta parchaning har bir gapi model orqali o'tkaziladi. Kerak bo'lmasa, `.env` da `SEARCH_HIGHLIGHT_SENTENCES=0` qilib o'chiriladi.

## Tizim qaysi holatlarda yaxshi ishlamaydi va uni qanday yaxshilash mumkin

Sinovlarda kuzatilgan zaif joylar va ularni yaxshilash yo'llari (batafsil: [docs/LIMITATIONS.md](docs/LIMITATIONS.md)):

| Holat | Nima bo'ladi | Qanday yaxshilash mumkin |
|---|---|---|
| **Sinonimlar** ("maosh" ↔ "ish haqi") | Kichik model o'zbekcha sinonimlarni bog'lamaydi: «maosh» so'rovida mos sahifa 115-o'rinda | Kattaroq model (`multilingual-e5-base/large`, `bge-m3`); sinonimlar lug'ati bilan so'rovni kengaytirish; o'z hujjatlarida fine-tuning |
| **Savollar ro'yxati va tayanch iboralar** | Ko'p mavzu so'zi bor bunday sahifalar turli so'rovlarda yuqoriga chiqadi | Bunday bloklarni aniqlab, vaznini pasaytirish; cross-encoder bilan qayta tartiblash (re-ranking) |
| **Aniq atama, raqam, qisqartma** | Vektor qidiruvi aniq so'z mosligini kafolatlamaydi | Hybrid qidiruv: PostgreSQL full-text yoki BM25 + vektor natijalarini birlashtirish (RRF) |
| **Jadval, formula, grafik** | Jadval satrlari va formula belgilaridan ma'nosiz matn chiqadi; grafikdagi ma'lumot olinmaydi | `page.find_tables()` bilan jadvalni "ustun: qiymat" ko'rinishida yozish; formulali bloklarni filtrlash |
| **Skanerlangan PDF** | Matn qatlami yo'q: hujjat "Xatolik" holatiga tushadi, sababi yoziladi | Tesseract OCR (`uzb`, `uzb_cyrl` til paketlari) |
| **Eski shriftlar** | Ba'zi harflar noto'g'ri kodlangan (`å` → `e`, `š` → `q` va h.k.) | Ma'lum almashtirishlar avtomatik tuzatiladi, o'qib bo'lmaydigan bloklar tashlab yuboriladi; qolganlari uchun OCR |
| **Foizni talqin qilish** | Mos va mos bo'lmagan natija orasidagi farq bir necha punkt (≈81–89%) | Foizni ehtimollik deb emas, tartib deb tushunish; real so'rovlar asosida chegara kalibrlash |
| **Tezlik va resurs** | CPU'da indekslash sekin, har bir jarayon ~1.1 GB RAM oladi, image katta | ONNX Runtime yoki int8 kvantizatsiya; GPU (`EMBEDDING_DEVICE=cuda`) |
| **Autentifikatsiya yo'q** | Istalgan foydalanuvchi hujjat yuklashi va o'chirishi mumkin | Ichki tarmoqda ishlatish yoki reverse proxy'da Basic Auth / VPN |

## Testlar

Testlar haqiqiy PostgreSQL + pgvector bazasida ishlaydi. Oddiy testlar 470 MB modelsiz ishlashi uchun soxta (deterministik) embedding modelidan foydalanadi. Haqiqiy model bilan integratsiya testlari alohida yoqiladi.

```bash
make test                                   # Docker ichida: unit testlar (model testlarisiz)
RUN_MODEL_TESTS=1 uv run pytest             # lokal: haqiqiy model bilan, PostgreSQL kerak
uv run ruff check . && uv run ruff format --check .
```

Oxirgi ishga tushirish natijasi (lokal, haqiqiy model bilan):

```
122 passed in 16.95s
```

Ruff: `All checks passed!`, `59 files already formatted`.

Testlar nimalarni qamraydi: yuklash va tekshirish (kengaytma, MIME, `%PDF` imzosi, hajm, sahifalar soni, dublikat), PDF'dan matn ajratish va tozalash, chunking, embedding prefikslari va normallashtirish, navbat va indekslash holatlari, o'chirish va qayta indekslash, qidiruv tartibi va top-10, o'xshashlik foizi aynan kosinus o'xshashligiga tengligi, kirill/lotin va eski shrift tuzatishlari. Batafsil: [docs/TESTING.md](docs/TESTING.md).

## Hujjatlar

| Hujjat | Mazmuni |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Komponentlar, ma'lumotlar oqimi, hujjat hayot sikli, ma'lumotlar bazasi |
| [docs/TECHNICAL_DECISIONS.md](docs/TECHNICAL_DECISIONS.md) | Har bir texnik qaror: sabab, muqobillar, murosalar |
| [docs/SEARCH_ALGORITHM.md](docs/SEARCH_ALGORITHM.md) | Matn ajratish, chunking, embedding, kosinus o'xshashligi |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | O'rnatish, sozlash, zaxira nusxa, muammolarni hal qilish |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | Cheklovlar va yaxshilash yo'llari |
| [docs/TESTING.md](docs/TESTING.md) | Test arxitekturasi va ishga tushirish |

## Litsenziya

MIT — [LICENSE](LICENSE). Ishlatilgan kutubxona va modellar: Django (BSD), pgvector (PostgreSQL License), PyMuPDF (AGPL-3.0), sentence-transformers (Apache-2.0), PyTorch (BSD), `multilingual-e5-small` (MIT), HTMX (0BSD).
