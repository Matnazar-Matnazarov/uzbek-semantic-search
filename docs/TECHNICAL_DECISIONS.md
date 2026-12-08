# Texnik qarorlar

Har bir muhim qaror uçun: **tanlangan yondaşuv**, **sabab**, **körib çiqilgan muqobillar** va **murosalar** (trade-off) keltirilgan. Qarorlar loyihaning haqiqiy hajmidan kelib çiqib qabul qilingan: 6–7 ta PDF, har biri 5–100 sahifa, ya'ni bir neça ming matn parçasi va bitta server.

---

## 1. Nega Django?

**Tanlov.** Django 5.2 LTS, Django ORM, Django Templates va interaktivlik uçun HTMX.

**Sabab.** Topşiriq Django'ni talab qiladi, lekin bu tanlov öz-özidan ham töğri: fayl yuklaş, formalar, CSRF himoyasi, migratsiyalar, şablonlar va test vositalari tayyor holda keladi. 5.2 — uzoq muddat qöllab-quvvatlanadigan (LTS) versiya, ya'ni serverda yillar davomida xavfsizlik yangilanişlarini oladi.

**Muqobillar.** FastAPI + alohida frontend (React/Vue); Django REST Framework + SPA.

**Murosalar.** SPA köproq interaktiv bölardi, lekin ikkinçi build tizimi, API qatlami va qöşimça kod kerak bölardi. HTMX bilan sahifa server tomonda render qilinadi, kerakli joylar (qidiruv natijalari, holat jadvali) esa qisman yangilanadi. JavaScript öçirilgan bölsa ham asosiy funksiyalar işlaydi.

---

## 2. Nega PostgreSQL?

**Tanlov.** PostgreSQL 17.

**Sabab.** Hujjatlar metama'lumotlari, matn parçalari va vektorlar bitta tranzaksion bazada turadi. Natijada:
- hujjat öçirilganda parçalar `ON DELETE CASCADE` orqali avtomatik öçadi;
- qayta indekslaşda eski va yangi parçalar bitta tranzaksiyada almaştiriladi;
- indekslaş holati ham şu yerda: Celery vazifasi hujjatni şartli `UPDATE` bilan egallaydi, takroriy xabar hujjatni ikki marta indekslamaydi;
- zaxira nusxa oliş bitta `pg_dump` bilan bajariladi.

**Muqobillar.** SQLite (sodda, lekin vektor qidiruvi va parallel yoziş uçun noqulay); MySQL.

**Murosalar.** Alohida servis (konteyner) kerak böladi, lekin Docker Compose buni foydalanuvçidan yaşiradi.

---

## 3. Nega pgvector?

**Tanlov.** PostgreSQL'ning `vector` kengaytmasi (`pgvector`), `vector(384)` ustuni va kosinus masofasi operatori `<=>`.

**Sabab.** Vektorlar boşqa ma'lumotlar bilan bir joyda saqlanadi: bitta SQL sörov bilan "faqat `ready` holatdagi hujjatlar parçalari orasidan eng yaqin 60 tasini, hujjat nomi bilan birga" oliş mumkin. Ma'lumotlar mosligini (consistency) alohida vektor baza bilan sinxronlaş muammosi umuman yöq.

**ANN indeks qöyilmagan.** Bizning hajmda (bir neça ming × 384 ölçam) aniq qidiruv (sequential scan) bir neça millisekund vaqt oladi va 100% aniq (recall = 1). HNSW yoki IVFFlat indeksi faqat yuz minglab parçalarda foyda beradi, lekin taxminiy natija qaytaradi va qöşimça sozlaş talab qiladi. Hajm ösganda bitta migratsiya bilan HNSW indeks qöşiş mumkin (`LIMITATIONS.md` ga qarang).

**Muqobillar.** FAISS (xotirada, alohida saqlaş/sinxronlaş kerak), Qdrant/Milvus/Weaviate (qöşimça servis), Elasticsearch/OpenSearch (oğir).

**Murosalar.** Juda katta hajmlarda maxsus vektor bazalar tezroq. Lekin bu loyiha uçun ular faqat murakkablik qöşadi.

---

## 4. Nega `intfloat/multilingual-e5-small`?

**Tanlov.** `intfloat/multilingual-e5-small`: 12 qatlamli, 384 ölçamli vektor, ~118 mln parametr, fayl hajmi ~470 MB, maksimal kiriş uzunligi 512 token. Model `.env` dagi `EMBEDDING_MODEL` orqali almaştiriladi.

**Sabab.**
- **Köp tilli**: 100 dan ortiq til, jumladan özbek tilidagi matnlar (mC4, Wikipedia va boşqalar) asosida öqitilgan XLM-RoBERTa tokenizatoriga ega.
- **Retrieval uçun öqitilgan**: E5 modellari aynan "sörov → mos parça" vazifasi uçun kontrastiv usulda öqitilgan (`query:` / `passage:` prefikslari bilan). Oddiy "gaplar öxşaşligi" modellaridan farqli ölaroq, qisqa sörov va uzun parça örtasidagi assimetriyani yaxşi biladi.
- **CPU'da işlaydi**: kiçik model. Ölçangan (noutbuk protsessori Intel i5-10210U): model ~1 s da yuklanadi, sörov embedding'i ~10 ms, jarayon xotirasi ~0.6 GB. Barça ölçovlar: [PERFORMANCE.md](PERFORMANCE.md).
- **Litsenziya**: MIT — tijoriy foydalanişga ruxsat beradi, pullik API kerak emas.

**Muqobillar.**
| Model | Ölçam | Izoh |
|---|---|---|
| `multilingual-e5-base` | 768 | Sifati biroz yuqori, lekin 2–3 baravar sekin va ~1.1 GB. |
| `multilingual-e5-large` / `bge-m3` | 1024 | Eng yaxşi sifat, lekin CPU'da sekin (~2.2 GB). Kuçli server yoki GPU bölsa tavsiya qilinadi. |
| `paraphrase-multilingual-MiniLM-L12-v2` | 384 | Tezroq, lekin retrieval uçun emas, gaplar öxşaşligi uçun öqitilgan; özbek tilida zaifroq. |
| OpenAI / Gemini embedding API | — | Şartga köra taqiqlangan (pullik kalit, ma'lumot taşqariga çiqadi). |

**Murosalar.** Kiçik model özbek tilining nozik jihatlarini (morfologiya, sinonimlar, terminlar) katta modellar darajasida tuşunmaydi. Natijalar bölimida bu oçiq körsatilgan. Model boşqa 384 ölçamli model bilan faqat `.env` orqali almaştiriladi. Boşqa ölçamli model uçun `vector(384)` ustunini migratsiya bilan özgartiriş va hujjatlarni qayta indekslaş kerak. Ilova işga tuşganda model ölçamini tekşiradi va mos kelmasa aniq xato beradi.

---

## 5. Nega kosinus öxşaşligi?

**Tanlov.** Kosinus öxşaşligi; vektorlar L2 böyiça normallanadi, pgvector'da `<=>` (kosinus masofasi) operatori işlatiladi.

**Sabab.** E5 modellari kosinus öxşaşligi bilan öqitilgan, şuning uçun model uçun "yaqinlik" aynan şu ölçov bilan ifodalanadi. Kosinus vektor uzunligiga boğliq emas, faqat yönalişni soliştiradi: uzun va qisqa parçalar teng şaroitda soliştiriladi. Normallangan vektorlar uçun kosinus = skalyar köpaytma.

**Muqobillar.** Evklid masofasi (L2), skalyar köpaytma (inner product).

**Murosalar.** Normallangan vektorlar uçun uçala ölçov bir xil tartib beradi. Kosinus esa eng tuşunarlisi va [-1, 1] oraliğida çegaralangan. Foiz körinişida körsatiş oson, lekin bu foiz ehtimollik emas (batafsil: `SEARCH_ALGORITHM.md`).

---

## 6. Nega chunking (parçalarga böliş)?

**Tanlov.** Har bir sahifa matni gaplar çegarasida ~256 tokengaça bölgan parçalarga bölinadi. Ketma-ket parçalar ~50 token (oxirgi 1–2 gap) bilan ustma-ust tuşadi (overlap). Parça heç qaçon ikki sahifani aralaştirmaydi.

**Sabab.**
- Model 512 tokendan keyingi matnni **kesib taşlaydi**: butun sahifani yoki hujjatni bitta vektorga aylantiriş ma'lumot yöqolişiga olib keladi.
- Bitta vektor köp mavzuni öz içiga olsa, ma'nosi "xiralaşadi". Qisqaroq parça esa aniq bir fikrni ifodalaydi.
- Natija aniq sahifaga boğlanişi kerak (topşiriq talabi).
- Overlap çegarada bölingan fikr heç bölmaganda bitta parçada töliq turişini ta'minlaydi.
- **Hajm ölçab tanlangan.** Dastlab 380/60 işlatilgan. Real hujjatlarda 200/40, 256/50 va 380/60 soliştirilganda 256/50 eng yaxşi MRR berdi (0.542; 380/60 da 0.468, 200/40 da 0.301). Jadval: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parçalarga-böliş).

**Token hisobi taxminiy emas.** Parça uzunligi modelning öz tokenizatori (XLM-R SentencePiece) bilan hisoblanadi. Özbek tilida bir söz örtaça 1.5–2.5 token böladi, şuning uçun "sözlar soni" böyiça hisoblaş işonçsiz.

**Muqobillar.** Belgilar soni böyiça qat'iy böliş (gap örtasidan kesadi); butun sahifa (512 tokendan oşadi); semantik chunking (har bir gap uçun embedding — indekslaşni bir neça barobar sekinlaştiradi).

**Murosalar.** Sahifalarni aralaştirmaslik sahifa raqamini aniq saqlaydi, lekin sahifa çegarasidan ötgan fikr ikkiga bölinadi. Bir sahifadagi ustma-ust parçalar qidiruvda takroriy natija bermasligi uçun har sahifadan faqat eng yaxşi parça olinadi.

---

## 7. Nega lokal inference va nega ONNX Runtime?

**Tanlov.** Model server içida, CPU'da işlaydi: model repozitoriysidagi tayyor ONNX nusxasi (`onnx/model.onnx`, `float32`) ONNX Runtime bilan, tokenlaş esa modelning asl SentencePiece fayli bilan. Model fayllari aniq commit böyiça (`EMBEDDING_MODEL_REVISION`) yuklanadi.

**Sabab.** Şartga köra pullik API işlatilmaydi. Bundan taşqari, hujjatlar taşkilot serveridan taşqariga çiqmaydi (maxfiylik), internetga boğliqlik yöq (birinçi yuklaşdan keyin `HF_HUB_OFFLINE=1` bilan butunlay oflayn işlaydi) va sörov uçun tölov yöq.

Dastlab model `sentence-transformers` + PyTorch bilan işlardi. Bizga faqat inference kerak, şuning uçun ONNX Runtime'ga ötildi: vektorlar bir xil (100 ta parçada PyTorch vektorlari bilan kosinus 1.0000, baholaşdagi barça örinlar va MRR özgarmadi), Docker image 2.34 GB dan ~0.7 GB ga, web jarayoni xotirasi ~1.1 GB dan ~0.6 GB ga tuşdi. Tokenizator ham almaştirildi: Hugging Face `tokenizers` `tokenizer.json` uçun ~280 MB, SentencePiece esa ~55 MB oladi.

**Muqobillar.**
- PyTorch + `sentence-transformers` — eng oddiy, lekin oğir (oldingi versiya).
- int8 kvantlangan ONNX model — xotira yana ~330 MB kam, indekslaş ~1.5 barobar tez, lekin sinovda MRR 0.542 dan 0.416 ga tuşdi. Sozlama sifatida qoldirilgan (`EMBEDDING_ONNX_FILE`).
- OpenVINO — Intel protsessorlarida tezroq bölişi mumkin, lekin qöşimça konvertatsiya va kattaroq boğliqlik.
- Taşqi API'lar — taqiqlangan.

**Murosalar.** Öz pooling kodimiz bor (mean pooling + L2 normallaş, ~10 qator): `sentence-transformers` buni avtomatik qilardi. Bu kod testlarda soxta ONNX sessiyasi bilan tekşiriladi, haqiqiy model bilan esa integratsiya testlari va PyTorch vektorlari bilan soliştiriş orqali. Tokenizator faqat XLM-RoBERTa luğatidagi modellar uçun (barça `multilingual-e5` modellari); boşqa oiladagi model uçun `XlmrTokenizer` ga muqobil yoziş kerak böladi. Batafsil: [PERFORMANCE.md](PERFORMANCE.md).

---

## 8. Nega Docker Compose?

**Tanlov.** `docker-compose.yml`: `db`, `setup`, `web`, `worker` servislari; uçta nomlangan volume (`pgdata`, `media`, `hf_cache`). Production uçun `docker-compose.prod.yml` qatlami Caddy'ni qöşadi. Barça amallar `Makefile` orqali bitta buyruq bilan bajariladi (`make up`, `make prod`, `make backup` ...).

**Sabab.** Topşiriq talabi: serverda Python kutubxonalarini yoki bazani qölda örnatmasdan, bir-ikki buyruq bilan işga tuşiriş. Compose:
- PostgreSQL + pgvector'ni tayyor image sifatida olib keladi;
- `healthcheck` va `depends_on: condition` orqali işga tuşiş tartibini boşqaradi (baza tayyor bölmagunça migratsiya boşlanmaydi);
- ma'lumotlar, PDF fayllar va model keşini volume'larda saqlaydi.

**Muqobillar.** Kubernetes (bitta server uçun ortiqça), systemd + virtualenv (qölda örnatiş talab qiladi), bitta "hammasi içida" konteyner (jarayonlarni boşqariş qiyin).

**Murosalar.** Serverda Docker örnatilgan bölişi kerak. Bu bitta umumiy talab va boşqa hamma narsa avtomatlaştirilgan.

### 8.1. Nega Caddy (Nginx emas)?

**Tanlov.** Production rejimida ilova oldida Caddy turadi (`deploy/Caddyfile`, `caddy:2-alpine` image).

**Sabab.**
- HTTPS sertifikatini Let's Encrypt'dan **avtomatik** oladi va yangilaydi: certbot, cron yoki qöşimça konfiguratsiya kerak emas. Domen `SITE_ADDRESS` özgaruvçisi orqali beriladi.
- Konfiguratsiya 20 qatorga yaqin va öqiş oson; HTTP → HTTPS yönaltiriş, HTTP/2 va HTTP/3, siqiş (`zstd`/`gzip`) standart holatda yoqilgan.
- Gunicorn töğridan-töğri internetga çiqmaydi: sekin mijozlar va katta yuklamalarni proxy qabul qiladi, `web` porti esa taşqariga umuman oçilmaydi.

**Muqobillar.** Nginx + certbot (köproq sozlaş va alohida sertifikat yangilaş jarayoni); Traefik (Docker label'lari bilan qulay, lekin bitta servis uçun murakkabroq). Serverda Nginx allaqaçon bölsa, ilovani lokal rejimda işga tuşirib, uning ortiga qöyiş mumkin ([DEPLOYMENT.md](DEPLOYMENT.md#7-boşqa-reverse-proxy-nginx-ortida)).

**Murosalar.** Statik fayllarni Caddy emas, WhiteNoise (Django içida) beradi: bu lokal va production rejimlarida bir xil işlaşini ta'minlaydi; bu hajmdagi ilova uçun tezlik farqi sezilmaydi.

---

## 9. Nega fon vazifalari uçun Celery + Redis?

**Tanlov.** Indekslaş Celery vazifasi (`documents.index_document`) sifatida alohida `worker` servisida bajariladi, Redis — xabar brokeri. Hujjat yuklanganda yoki "Qayta indekslaş" bosilganda tranzaksiya yakunlangaç (`transaction.on_commit`) Redis'ga "N-hujjatni indeksla" xabari yuboriladi.

**Sabab.**
- Indekslaşni web sörov içida qilib bölmaydi: 100 sahifali PDF bir neça daqiqa oladi. Fon jarayoni kerak.
- Celery — Django'da fon vazifalari uçun eng keng tarqalgan vosita: `acks_late`, qayta urinişlar, warm shutdown (töxtaşdan oldin joriy vazifani tugatiş), monitoring (`celery inspect`, Flower) tayyor. Uni köp jamoalar biladi, şuning uçun kodni qöllab-quvvatlaş oson.
- Redis yengil (böş holatda bir neça MB RAM) va Celery uçun eng köp işlatiladigan broker.
- Worker xabar kelişi bilan işlaydi: bazani har bir neça soniyada tekşiriş (polling) kerak emas.
- Natija backend'i yöq (`CELERY_TASK_IGNORE_RESULT`): natija baribir `Document` qatorida (holat, foiz, xato matni).

**Işonçlilik.** Redis faqat transport; hujjat holatining yagona manbai — PostgreSQL'dagi `Document` qatori.
- Vazifa avval hujjatni şartli `UPDATE` bilan egallaydi: `pending` → `extracting` (`claim_document`). Bitta hujjat uçun ikki xabar kelsa, faqat bittasi yutadi, ikkinçisi `skipped` bilan tugaydi. Şuning uçun takroriy xabar xavfsiz, ikki marta bosilgan "Qayta indekslaş" tugmasi ham.
- Xabar `on_commit` dan keyin yuboriladi: worker hali bazaga yozilmagan qatorni körmaydi.
- Redis işlamasa yuklaş baribir muvaffaqiyatli: hujjat `pending` qoladi, xato logga yoziladi. Worker işga tuşganda barça `pending` hujjatlarni navbatga qayta yuboradi (`enqueue_pending_documents`).
- `acks_late` va `task_reject_on_worker_lost`: worker hujjat örtasida öçsa, xabar yöqolmaydi. Worker qayta işga tuşganda `extracting`/`indexing` holatida qolgan hujjatlar `pending` ga qaytariladi.
- Redis AOF (`--appendonly yes`) va `noeviction` siyosati bilan işlaydi: navbat Redis qayta işga tuşganda saqlanadi, xotira tölsa xabarlar jim öçirilmaydi.

Bularning hammasi Docker'da tekşirildi: Redis töxtatilganda hujjat `pending` qoldi va worker qayta işga tuşgaç indekslandi; worker indekslaş örtasida `SIGKILL` bilan öldirilganda hujjat qayta işga tuşgaç boşidan indekslandi.

**Worker sozlamasi.** `--pool=solo --concurrency=1`: bitta jarayon, bir vaqtda bitta hujjat, `worker_prefetch_multiplier=1`. ONNX Runtime bitta hujjatda barça yadrolarni işlatadi; ikkinçi jarayon tezlik bermaydi, faqat model xotirasini (~0.6 GB) ikki barobar qiladi. `prefork` örniga `solo`: qöşimça ota jarayon yöq, model va vazifa bitta jarayonda.

**Muqobillar.** Bazadagi navbat (`SELECT ... FOR UPDATE SKIP LOCKED` va polling: komponent kam, lekin qayta urinişlar, monitoring va töxtaş mantiğini özimiz yozişimiz kerak); RQ, Dramatiq, Huey (yengilroq, lekin kamroq tarqalgan); web jarayonida thread (Gunicorn worker qayta işga tuşsa iş yöqoladi).

**Murosalar.** Ikki qöşimça qism: Redis konteyneri va Celery kutubxonasi. Uzilib qolgan hujjatlarni worker işga tuşganda qaytariş bitta worker'ga möljallangan; bir neçta worker uçun "heartbeat" (oxirgi faollik vaqti) ustuni kerak ([LIMITATIONS.md](LIMITATIONS.md)).

---

## 10. Nega mikroservislar emas?

**Tanlov.** Bitta Django kod bazasi, ikki jarayon (web va worker) bir xil image'dan işga tuşadi.

**Sabab.** Embedding, indekslaş va qidiruv bir-biriga qattiq boğliq va bitta ma'lumotlar modelini işlatadi. Ularni alohida servislarga ajratiş tarmoq çaqiruvlari, versiyalar mosligi va deploy murakkabligini qöşadi, lekin bu hajmda heç qanday foyda bermaydi. Kod esa modullarga ajratilgan (`services/`), şuning uçun kerak bölsa, masalan, embedding'ni alohida servisga çiqariş oson.

**Murosalar.** Web va worker modelni alohida-alohida xotiraga yuklaydi (ölçangan: web ~0.6 GB, worker indekslaş paytida ~1.05 GB gaça). Bu soddalik uçun maqbul narx.

---

## 11. Qöşimça qarorlar

| Qaror | Sabab |
|---|---|
| Apostroflarni birxillaştiriş (`oʻ`, `o‘`, `o’`, `` o` `` → `o'`) | Bir xil sözning turli yozilişi modelga turli tokenlar bölib boradi. Normallaştiriş ham parçalarga, ham sörovga bir xil qöllanadi. |
| Özbek kirill matnini lotinga transliteratsiya qiliş (faqat embedding uçun) | Köplab rasmiy hujjatlar kirillda. Lotinça sörov kirillça parçani (va aksinça) topişi uçun ikkalasi ham bir yozuvga keltiriladi. Matn faqat özbekçaga xos harflar (ў, қ, ғ, ҳ) bölsa transliteratsiya qilinadi, şuning uçun rusça matnga tegilmaydi. Foydalanuvçiga asl matn körsatiladi. |
| Yangi alifbo (Ö, Ğ, Ş, Ç) harflarini klassik lotinga ögiriş (faqat embedding uçun) | 2026-yilda qabul qilingan alifboda yozilgan PDF va sörovlar paydo böladi, model esa klassik yozuvda öqitilgan (`Ish` — bitta token, `Iş` — ikki bölak). Ögiriş 1:1 (`ö→o'`, `ğ→g'`, `ş→sh`, `ç→ch`, katta harflar ham), şuning uçun «Iş haqi», «Ish haqi» va «Иш ҳақи» bir xil vektor beradi. Bu harflar rusça va inglizça matnda uçramaydi. |
| Interfeys yangi alifboda, URL'lar ASCII'da | Sayt matnlari 2026-yilgi alifboda ("Hujjatlarni yuklaş", "Öxşaşlik"). URL'lar (`/hujjatlar/5/ochirish/`) va kod ASCII'da qoldirilgan: ASCII bölmagan URL'lar kodlanib ketadi va ularni teriş noqulay. |
| Takrorlanuvçi sarlavha/pastki yozuvlarni (running header/footer) va sahifa raqamlarini olib taşlaş | Har sahifada takrorlanadigan "kitob nomi" yoki "12" kabi satrlar barça parçalarga bir xil şovqin qöşadi va öxşaşlikni sun'iy ravişda oşiradi. |
| Mundarijadagi nuqta töldiruvçilarni (`.......`) olib taşlaş | Ular tokenlarni behuda sarflaydi. |
| Eski şriftlar buzgan harflarni tuzatiş (`å→e`, `š→q`, lotin söz içidagi kirillça `е`, `о` ...) va öqib bölmaydigan bloklarni taşlab yuboriş | Sinovdagi 2008-yilgi darslikda `mehnat` sözi `måhnat` bölib ajratilgan edi: model bunday sözni tanimaydi. Ma'nosiz belgilar zanjiri esa har qanday sörovga tasodifiy yaqin bölib qolişi mumkin. |
| Har sahifadan bitta natija | Ustma-ust parçalar deyarli bir xil; foydalanuvçiga turli joylarni körsatiş foydaliroq. Tartib buzilmaydi: har doim eng yuqori ballisi qoladi. |
| Natija içidagi eng mos gapni semantik belgilaş, gap vektorlari oldindan hisoblangan | Kalit sözlar böyiça emas, aynan şu model bilan har bir gapning sörovga yaqinligi hisoblanadi. Gap vektorlari indekslaşda hisoblanib, parça bilan `float16` körinişida saqlanadi: qidiruvda model faqat sörov uçun çaqiriladi (avval har qidiruvda ~70–80 gap modeldan ötardi va javob 1.3–2.6 s edi). |
| Hujjatda vektorlar qaysi model bilan hisoblangani saqlanadi (`embedding_model`) | Model, uning commit'i yoki ONNX fayli almaşsa, worker eski hujjatlarni avtomatik qayta indekslaydi. Turli modellarning vektorlari bir bazada aralaşib, qidiruv jimgina buzilib qolmaydi. |
| SHA-256 böyiça dublikat tekşiruvi | Fayl nomi boşqaça bölsa ham bir xil fayl ikki marta indekslanmaydi va natijalar ikkilanmaydi. |
| PDF'ni `id` böyiça view orqali beriş | Fayl tizimidagi yöl heç qaçon URL'da körinmaydi. Brauzerdagi PDF köruvçi `#page=N` orqali kerakli sahifada oçiladi. |
