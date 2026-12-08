# Texnik qarorlar

Har bir muhim qaror uchun: **tanlangan yondashuv**, **sabab**, **ko'rib chiqilgan muqobillar** va **murosalar** (trade-off) keltirilgan. Qarorlar loyihaning haqiqiy hajmidan kelib chiqib qabul qilingan: 6–7 ta PDF, har biri 5–100 sahifa, ya'ni bir necha ming matn parchasi va bitta server.

---

## 1. Nega Django?

**Tanlov.** Django 5.2 LTS, Django ORM, Django Templates va interaktivlik uchun HTMX.

**Sabab.** Topshiriq Django'ni talab qiladi, lekin bu tanlov o'z-o'zidan ham to'g'ri: fayl yuklash, formalar, CSRF himoyasi, migratsiyalar, shablonlar va test vositalari tayyor holda keladi. 5.2 — uzoq muddat qo'llab-quvvatlanadigan (LTS) versiya, ya'ni serverda yillar davomida xavfsizlik yangilanishlarini oladi.

**Muqobillar.** FastAPI + alohida frontend (React/Vue); Django REST Framework + SPA.

**Murosalar.** SPA ko'proq interaktiv bo'lardi, lekin ikkinchi build tizimi, API qatlami va qo'shimcha kod kerak bo'lardi. HTMX bilan sahifa server tomonda render qilinadi, kerakli joylar (qidiruv natijalari, holat jadvali) esa qisman yangilanadi. JavaScript o'chirilgan bo'lsa ham asosiy funksiyalar ishlaydi.

---

## 2. Nega PostgreSQL?

**Tanlov.** PostgreSQL 17.

**Sabab.** Hujjatlar metama'lumotlari, matn parchalari va vektorlar bitta tranzaksion bazada turadi. Natijada:
- hujjat o'chirilganda parchalar `ON DELETE CASCADE` orqali avtomatik o'chadi;
- qayta indekslashda eski va yangi parchalar bitta tranzaksiyada almashtiriladi;
- navbat uchun `SELECT ... FOR UPDATE SKIP LOCKED` dan foydalanish mumkin (alohida broker kerak emas);
- zaxira nusxa olish bitta `pg_dump` bilan bajariladi.

**Muqobillar.** SQLite (sodda, lekin vektor qidiruvi va parallel yozish uchun noqulay); MySQL.

**Murosalar.** Alohida servis (konteyner) kerak bo'ladi, lekin Docker Compose buni foydalanuvchidan yashiradi.

---

## 3. Nega pgvector?

**Tanlov.** PostgreSQL'ning `vector` kengaytmasi (`pgvector`), `vector(384)` ustuni va kosinus masofasi operatori `<=>`.

**Sabab.** Vektorlar boshqa ma'lumotlar bilan bir joyda saqlanadi: bitta SQL so'rov bilan "faqat `ready` holatdagi hujjatlar parchalari orasidan eng yaqin 60 tasini, hujjat nomi bilan birga" olish mumkin. Ma'lumotlar mosligini (consistency) alohida vektor baza bilan sinxronlash muammosi umuman yo'q.

**ANN indeks qo'yilmagan.** Bizning hajmda (bir necha ming × 384 o'lcham) aniq qidiruv (sequential scan) bir necha millisekund vaqt oladi va 100% aniq (recall = 1). HNSW yoki IVFFlat indeksi faqat yuz minglab parchalarda foyda beradi, lekin taxminiy natija qaytaradi va qo'shimcha sozlash talab qiladi. Hajm o'sganda bitta migratsiya bilan HNSW indeks qo'shish mumkin (`LIMITATIONS.md` ga qarang).

**Muqobillar.** FAISS (xotirada, alohida saqlash/sinxronlash kerak), Qdrant/Milvus/Weaviate (qo'shimcha servis), Elasticsearch/OpenSearch (og'ir).

**Murosalar.** Juda katta hajmlarda maxsus vektor bazalar tezroq. Lekin bu loyiha uchun ular faqat murakkablik qo'shadi.

---

## 4. Nega `intfloat/multilingual-e5-small`?

**Tanlov.** `intfloat/multilingual-e5-small`: 12 qatlamli, 384 o'lchamli vektor, ~118 mln parametr, fayl hajmi ~470 MB, maksimal kirish uzunligi 512 token. Model `.env` dagi `EMBEDDING_MODEL` orqali almashtiriladi.

**Sabab.**
- **Ko'p tilli**: 100 dan ortiq til, jumladan o'zbek tilidagi matnlar (mC4, Wikipedia va boshqalar) asosida o'qitilgan XLM-RoBERTa tokenizatoriga ega.
- **Retrieval uchun o'qitilgan**: E5 modellari aynan "so'rov → mos parcha" vazifasi uchun kontrastiv usulda o'qitilgan (`query:` / `passage:` prefikslari bilan). Oddiy "gaplar o'xshashligi" modellaridan farqli o'laroq, qisqa so'rov va uzun parcha o'rtasidagi assimetriyani yaxshi biladi.
- **CPU'da ishlaydi**: kichik model. O'lchangan (noutbuk protsessori Intel i5-10210U): model 2.3 s da yuklanadi, so'rov embedding'i va pgvector qidiruvi birgalikda ~25 ms, 713 sahifali to'plam (2032 parcha) 2.7–3.5 daqiqada indekslanadi.
- **Litsenziya**: MIT — tijoriy foydalanishga ruxsat beradi, pullik API kerak emas.

**Muqobillar.**
| Model | O'lcham | Izoh |
|---|---|---|
| `multilingual-e5-base` | 768 | Sifati biroz yuqori, lekin 2–3 baravar sekin va ~1.1 GB. |
| `multilingual-e5-large` / `bge-m3` | 1024 | Eng yaxshi sifat, lekin CPU'da sekin (~2.2 GB). Kuchli server yoki GPU bo'lsa tavsiya qilinadi. |
| `paraphrase-multilingual-MiniLM-L12-v2` | 384 | Tezroq, lekin retrieval uchun emas, gaplar o'xshashligi uchun o'qitilgan; o'zbek tilida zaifroq. |
| OpenAI / Gemini embedding API | — | Shartga ko'ra taqiqlangan (pullik kalit, ma'lumot tashqariga chiqadi). |

**Murosalar.** Kichik model o'zbek tilining nozik jihatlarini (morfologiya, sinonimlar, terminlar) katta modellar darajasida tushunmaydi. Natijalar bo'limida bu ochiq ko'rsatilgan. Model boshqa 384 o'lchamli model bilan faqat `.env` orqali almashtiriladi. Boshqa o'lchamli model uchun `vector(384)` ustunini migratsiya bilan o'zgartirish va hujjatlarni qayta indekslash kerak. Ilova ishga tushganda model o'lchamini tekshiradi va mos kelmasa aniq xato beradi.

---

## 5. Nega kosinus o'xshashligi?

**Tanlov.** Kosinus o'xshashligi; vektorlar L2 bo'yicha normallanadi, pgvector'da `<=>` (kosinus masofasi) operatori ishlatiladi.

**Sabab.** E5 modellari kosinus o'xshashligi bilan o'qitilgan, shuning uchun model uchun "yaqinlik" aynan shu o'lchov bilan ifodalanadi. Kosinus vektor uzunligiga bog'liq emas, faqat yo'nalishni solishtiradi: uzun va qisqa parchalar teng sharoitda solishtiriladi. Normallangan vektorlar uchun kosinus = skalyar ko'paytma.

**Muqobillar.** Evklid masofasi (L2), skalyar ko'paytma (inner product).

**Murosalar.** Normallangan vektorlar uchun uchala o'lchov bir xil tartib beradi. Kosinus esa eng tushunarlisi va [-1, 1] oralig'ida chegaralangan. Foiz ko'rinishida ko'rsatish oson, lekin bu foiz ehtimollik emas (batafsil: `SEARCH_ALGORITHM.md`).

---

## 6. Nega chunking (parchalarga bo'lish)?

**Tanlov.** Har bir sahifa matni gaplar chegarasida ~256 tokengacha bo'lgan parchalarga bo'linadi. Ketma-ket parchalar ~50 token (oxirgi 1–2 gap) bilan ustma-ust tushadi (overlap). Parcha hech qachon ikki sahifani aralashtirmaydi.

**Sabab.**
- Model 512 tokendan keyingi matnni **kesib tashlaydi**: butun sahifani yoki hujjatni bitta vektorga aylantirish ma'lumot yo'qolishiga olib keladi.
- Bitta vektor ko'p mavzuni o'z ichiga olsa, ma'nosi "xiralashadi". Qisqaroq parcha esa aniq bir fikrni ifodalaydi.
- Natija aniq sahifaga bog'lanishi kerak (topshiriq talabi).
- Overlap chegarada bo'lingan fikr hech bo'lmaganda bitta parchada to'liq turishini ta'minlaydi.
- **Hajm o'lchab tanlangan.** Dastlab 380/60 ishlatilgan. Real hujjatlarda 200/40, 256/50 va 380/60 solishtirilganda 256/50 eng yaxshi MRR berdi (0.542; 380/60 da 0.468, 200/40 da 0.301). Jadval: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parchalarga-bolish).

**Token hisobi taxminiy emas.** Parcha uzunligi modelning o'z tokenizatori (XLM-R SentencePiece) bilan hisoblanadi. O'zbek tilida bir so'z o'rtacha 1.5–2.5 token bo'ladi, shuning uchun "so'zlar soni" bo'yicha hisoblash ishonchsiz.

**Muqobillar.** Belgilar soni bo'yicha qat'iy bo'lish (gap o'rtasidan kesadi); butun sahifa (512 tokendan oshadi); semantik chunking (har bir gap uchun embedding — indekslashni bir necha barobar sekinlashtiradi).

**Murosalar.** Sahifalarni aralashtirmaslik sahifa raqamini aniq saqlaydi, lekin sahifa chegarasidan o'tgan fikr ikkiga bo'linadi. Bir sahifadagi ustma-ust parchalar qidiruvda takroriy natija bermasligi uchun har sahifadan faqat eng yaxshi parcha olinadi.

---

## 7. Nega lokal inference?

**Tanlov.** Model `sentence-transformers` + PyTorch (CPU build) orqali server ichida ishlaydi. GPU bo'lsa `EMBEDDING_DEVICE=auto` uni avtomatik ishlatadi.

**Sabab.** Shartga ko'ra pullik API ishlatilmaydi. Bundan tashqari, hujjatlar tashkilot serveridan tashqariga chiqmaydi (maxfiylik), internetga bog'liqlik yo'q (birinchi yuklashdan keyin `HF_HUB_OFFLINE=1` bilan butunlay oflayn ishlaydi) va so'rov uchun to'lov yo'q.

**Muqobillar.** Tashqi API'lar (taqiqlangan); ONNX Runtime (PyTorch'siz, image kichikroq bo'lardi).

**Murosalar.** Ilova image'i PyTorch tufayli ~2.3 GB, har bir jarayon (model bilan) ~0.7–1.1 GB RAM egallaydi. Image hajmini kamaytirish uchun PyTorch'ning faqat CPU versiyasi ishlatiladi (CUDA versiyasidan ~5 baravar kichik). ONNX'ga o'tish keyingi optimallashtirish sifatida [LIMITATIONS.md](LIMITATIONS.md) da ko'rsatilgan.

---

## 8. Nega Docker Compose?

**Tanlov.** `docker-compose.yml`: `db`, `setup`, `web`, `worker` servislari; uchta nomlangan volume (`pgdata`, `media`, `hf_cache`). Production uchun `docker-compose.prod.yml` qatlami Caddy'ni qo'shadi. Barcha amallar `Makefile` orqali bitta buyruq bilan bajariladi (`make up`, `make prod`, `make backup` ...).

**Sabab.** Topshiriq talabi: serverda Python kutubxonalarini yoki bazani qo'lda o'rnatmasdan, bir-ikki buyruq bilan ishga tushirish. Compose:
- PostgreSQL + pgvector'ni tayyor image sifatida olib keladi;
- `healthcheck` va `depends_on: condition` orqali ishga tushish tartibini boshqaradi (baza tayyor bo'lmaguncha migratsiya boshlanmaydi);
- ma'lumotlar, PDF fayllar va model keshini volume'larda saqlaydi.

**Muqobillar.** Kubernetes (bitta server uchun ortiqcha), systemd + virtualenv (qo'lda o'rnatish talab qiladi), bitta "hammasi ichida" konteyner (jarayonlarni boshqarish qiyin).

**Murosalar.** Serverda Docker o'rnatilgan bo'lishi kerak. Bu bitta umumiy talab va boshqa hamma narsa avtomatlashtirilgan.

### 8.1. Nega Caddy (Nginx emas)?

**Tanlov.** Production rejimida ilova oldida Caddy turadi (`deploy/Caddyfile`, `caddy:2-alpine` image).

**Sabab.**
- HTTPS sertifikatini Let's Encrypt'dan **avtomatik** oladi va yangilaydi: certbot, cron yoki qo'shimcha konfiguratsiya kerak emas. Domen `SITE_ADDRESS` o'zgaruvchisi orqali beriladi.
- Konfiguratsiya 20 qatorga yaqin va o'qish oson; HTTP → HTTPS yo'naltirish, HTTP/2 va HTTP/3, siqish (`zstd`/`gzip`) standart holatda yoqilgan.
- Gunicorn to'g'ridan-to'g'ri internetga chiqmaydi: sekin mijozlar va katta yuklamalarni proxy qabul qiladi, `web` porti esa tashqariga umuman ochilmaydi.

**Muqobillar.** Nginx + certbot (ko'proq sozlash va alohida sertifikat yangilash jarayoni); Traefik (Docker label'lari bilan qulay, lekin bitta servis uchun murakkabroq). Serverda Nginx allaqachon bo'lsa, ilovani lokal rejimda ishga tushirib, uning ortiga qo'yish mumkin ([DEPLOYMENT.md](DEPLOYMENT.md#7-boshqa-reverse-proxy-nginx-ortida)).

**Murosalar.** Statik fayllarni Caddy emas, WhiteNoise (Django ichida) beradi: bu lokal va production rejimlarida bir xil ishlashini ta'minlaydi; bu hajmdagi ilova uchun tezlik farqi sezilmaydi.

---

## 9. Nega Celery + Redis emas, balki ma'lumotlar bazasidagi navbat?

**Tanlov.** Alohida `worker` servisi (`python manage.py run_indexer`) `documents` jadvalining o'zini navbat sifatida ishlatadi: `status='pending'` bo'lgan eng eski hujjat `SELECT ... FOR UPDATE SKIP LOCKED` bilan olinadi.

**Sabab.**
- Ish hajmi juda kichik: kuniga bir nechta hujjat, har biri bir necha soniyadan bir necha daqiqagacha indekslanadi.
- Indekslashni web so'rov ichida qilib bo'lmaydi (100 sahifali PDF so'rov vaqtini oshirib yuboradi), shuning uchun fon jarayoni haqiqatan kerak. Lekin buning uchun broker shart emas.
- Navbat va holat bitta joyda: "hujjat navbatda" va "hujjat holati" hech qachon bir-biridan farq qilmaydi. Celery'da vazifa yo'qolsa yoki ikki marta bajarilsa, bazadagi holat bilan nomuvofiqlik paydo bo'lishi mumkin.
- Takroriy indekslash oldini olinadi: `SKIP LOCKED` va shartli `UPDATE` ikki marta bosilgan "Qayta indekslash" tugmasini ham, ikki worker'ni ham xavfsiz qiladi.
- Worker qulab tushsa, qayta ishga tushganda yarim qolgan hujjatlar navbatga qaytariladi.

**Muqobillar.** Celery + Redis (2 ta qo'shimcha komponent, monitoring va sozlash); Django-Q / Huey; web jarayonida thread (Gunicorn worker qayta ishga tushsa ish yo'qoladi).

**Murosalar.** Polling (har 2 soniyada bo'sh navbatni tekshirish) bazaga juda kichik yuk beradi. Yuqori yuklamada yoki o'nlab worker kerak bo'lsa, Celery'ga o'tish mantiqli bo'ladi; servis qatlami (`index_document`) bunga tayyor — faqat chaqiruvchi o'zgaradi.

---

## 10. Nega mikroservislar emas?

**Tanlov.** Bitta Django kod bazasi, ikki jarayon (web va worker) bir xil image'dan ishga tushadi.

**Sabab.** Embedding, indekslash va qidiruv bir-biriga qattiq bog'liq va bitta ma'lumotlar modelini ishlatadi. Ularni alohida servislarga ajratish tarmoq chaqiruvlari, versiyalar mosligi va deploy murakkabligini qo'shadi, lekin bu hajmda hech qanday foyda bermaydi. Kod esa modullarga ajratilgan (`services/`), shuning uchun kerak bo'lsa, masalan, embedding'ni alohida servisga chiqarish oson.

**Murosalar.** Web va worker modelni alohida-alohida xotiraga yuklaydi (o'lchangan: web ~0.7 GB, indekslash paytida worker ~1.1 GB). Bu soddalik uchun maqbul narx.

---

## 11. Qo'shimcha qarorlar

| Qaror | Sabab |
|---|---|
| Apostroflarni birxillashtirish (`oʻ`, `o‘`, `o’`, `` o` `` → `o'`) | Bir xil so'zning turli yozilishi modelga turli tokenlar bo'lib boradi. Normallashtirish ham parchalarga, ham so'rovga bir xil qo'llanadi. |
| O'zbek kirill matnini lotinga transliteratsiya qilish (faqat embedding uchun) | Ko'plab rasmiy hujjatlar kirillda. Lotincha so'rov kirillcha parchani (va aksincha) topishi uchun ikkalasi ham bir yozuvga keltiriladi. Matn faqat o'zbekchaga xos harflar (ў, қ, ғ, ҳ) bo'lsa transliteratsiya qilinadi, shuning uchun ruscha matnga tegilmaydi. Foydalanuvchiga asl matn ko'rsatiladi. |
| Takrorlanuvchi sarlavha/pastki yozuvlarni (running header/footer) va sahifa raqamlarini olib tashlash | Har sahifada takrorlanadigan "kitob nomi" yoki "12" kabi satrlar barcha parchalarga bir xil shovqin qo'shadi va o'xshashlikni sun'iy ravishda oshiradi. |
| Mundarijadagi nuqta to'ldiruvchilarni (`.......`) olib tashlash | Ular tokenlarni behuda sarflaydi. |
| Eski shriftlar buzgan harflarni tuzatish (`å→e`, `š→q`, lotin so'z ichidagi kirillcha `е`, `о` ...) va o'qib bo'lmaydigan bloklarni tashlab yuborish | Sinovdagi 2008-yilgi darslikda `mehnat` so'zi `måhnat` bo'lib ajratilgan edi: model bunday so'zni tanimaydi. Ma'nosiz belgilar zanjiri esa har qanday so'rovga tasodifiy yaqin bo'lib qolishi mumkin. |
| Har sahifadan bitta natija | Ustma-ust parchalar deyarli bir xil; foydalanuvchiga turli joylarni ko'rsatish foydaliroq. Tartib buzilmaydi: har doim eng yuqori ballisi qoladi. |
| Natija ichidagi eng mos gapni semantik belgilash | Kalit so'zlar bo'yicha emas, aynan shu model bilan har bir gapning so'rovga yaqinligi hisoblanadi. Shuning uchun so'rovdagi so'zlar bo'lmasa ham to'g'ri gap belgilanadi. |
| SHA-256 bo'yicha dublikat tekshiruvi | Fayl nomi boshqacha bo'lsa ham bir xil fayl ikki marta indekslanmaydi va natijalar ikkilanmaydi. |
| PDF'ni `id` bo'yicha view orqali berish | Fayl tizimidagi yo'l hech qachon URL'da ko'rinmaydi. Brauzerdagi PDF ko'ruvchi `#page=N` orqali kerakli sahifada ochiladi. |
