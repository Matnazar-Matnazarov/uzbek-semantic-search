# Savol-javoblar: nima uçun aynan şunday qilingan

Bu hujjat loyiha haqida eng köp beriladigan texnik savollarga qisqa va asosli javoblar beradi: nima qilingan, nima uçun va qanday muqobillar körib çiqilgan. Har bir javob kod yoki ölçov bilan tasdiqlangan; batafsil ma'lumot uçun havolalar berilgan.

**Mundarija**

1. [Umumiy](#1-umumiy)
2. [Model va embedding](#2-model-va-embedding)
3. [Matn, alifbo va chunking](#3-matn-alifbo-va-chunking)
4. [Qidiruv va öxşaşlik foizi](#4-qidiruv-va-öxşaşlik-foizi)
5. [Tezlik va resurslar](#5-tezlik-va-resurslar)
6. [Ma'lumotlar bazasi, navbat va işonçlilik](#6-malumotlar-bazasi-navbat-va-işonçlilik)
7. [Xavfsizlik](#7-xavfsizlik)
8. [Testlar va sifatni ölçaş](#8-testlar-va-sifatni-ölçaş)
9. [Masştablaş va keyingi qadamlar](#9-masştablaş-va-keyingi-qadamlar)

---

## 1. Umumiy

**Ilova qisqaça qanday işlaydi?**

PDF yuklanadi → fon jarayoni (`worker`) sahifalar matnini ajratadi, tozalaydi, ~256 tokenlik parçalarga böladi → har bir parça neyron tarmoq yordamida 384 ta sondan iborat vektorga aylantiriladi va PostgreSQL'ga (pgvector) yoziladi. Qidiruvda sörov ham vektorga aylantiriladi va bazadan unga yönalişi eng yaqin 10 ta parça olinadi. Kod böyiça yöl: [CODE_WALKTHROUGH.md](CODE_WALKTHROUGH.md).

**Nega kalit söz qidiruvi emas, semantik qidiruv?**

Kalit söz qidiruvi faqat bir xil sözlarni topadi: "iş haqi" sörovi "mehnat haqi" yoki "xodimga tölanadigan haq" yozilgan sahifani topmaydi, söz şakllari (hisoblanadi / hisoblaş / hisob-kitob) ham muammo. Embedding modeli matnning ma'nosini vektorga aylantiradi: ma'nosi yaqin matnlarning vektorlari ham yaqin böladi. Sinovda «Kreditlar narxlarga qanday ta'sir qiladi?» sörovi "inflyatsiya" sözi yöq bölsa ham kreditlar va inflyatsiya haqidagi tadqiqotni topdi, kirill yozuvidagi sörov esa lotin yozuvidagi darslikdan formulani topdi.

**Natijalarni çiroyli qiliş uçun biror "hiyla" işlatilganmi?**

Yöq. Tartib faqat kosinus öxşaşligi böyiça. Kalit söz böyiça ball qöşiş, natijalarni qölda tanlaş yoki foizni "kuçaytiriş" yöq. Ekrandagi foiz bazadagi kosinus öxşaşligining aynan özi (`test_similarity_is_plain_cosine_similarity` testi buni NumPy bilan alohida hisoblab tekşiradi). Yaxşi işlamagan sörovlar README'da oçiq körsatilgan.

## 2. Model va embedding

**Embedding nima?**

Matnni belgilangan uzunlikdagi sonlar röyxatiga (vektorga) aylantiriş. Bu loyihada har bir parça va sörov 384 ölçamli vektor. Model şunday öqitilganki, savol va unga javob böladigan matnning vektorlari bir-biriga yaqin yönalişda böladi.

**Nega `intfloat/multilingual-e5-small`?**

- Köp tilli: özbek tilini (lotin va kirill) biladi, XLM-RoBERTa tokenizatori 250 ming tokenli luğatga ega.
- Aynan qidiruv uçun öqitilgan: "qisqa sörov → uzun parça" juftliklarida kontrastiv öqitilgan. Oddiy "gaplar öxşaşligi" modellari bu assimetriyani yomonroq biladi.
- Kiçik: 118 mln parametr, CPU'da işlaydi, GPU şart emas.
- MIT litsenziyasi, lokal işlaydi, hujjatlar serverdan taşqariga çiqmaydi.

Kattaroq modellar (`multilingual-e5-base/large`, `bge-m3`) aniqroq, lekin CPU'da 3–10 barobar sekin va 2–5 barobar köp xotira oladi. Model `.env` orqali almaştiriladi ([TECHNICAL_DECISIONS.md](TECHNICAL_DECISIONS.md)).

**`query:` va `passage:` prefikslari nima uçun kerak?**

E5 modellari şu prefikslar bilan öqitilgan: model sörov va hujjat parçasini turliça kodlaşni örgangan. Prefikssiz yoki notöğri prefiks bilan sifat sezilarli pasayadi. Parçalar `passage: ...`, sörovlar `query: ...` bilan kodlanadi; bu testlarda tekşiriladi.

**Vektor qanday hosil böladi (mean pooling)?**

Transformer har bir token uçun 384 ölçamli vektor qaytaradi. Matn vektori — padding'dan taşqari barça token vektorlarining örtaçasi (mean pooling), söng uzunligi 1 ga keltiriladi (L2 normallaştiriş). Uzunligi 1 bölgani uçun kosinus öxşaşligi oddiy skalyar köpaytmaga teng. Kod: `OnnxEncoder.encode`.

**Nega PyTorch emas, ONNX Runtime?**

Bizga faqat inference (öqitiş emas) kerak. Model egalari Hugging Face'da ONNX nusxasini ham çiqargan. ONNX Runtime bilan:

| | PyTorch + sentence-transformers | ONNX Runtime |
|---|---|---|
| Docker image | 2.34 GB | 0.70 GB |
| Vektorlar | — | PyTorch bilan bir xil (100 ta parçada kosinus 1.0000; baholaşdagi barça örinlar özgarmadi) |

Natija özgarmagan, resurs esa ança kamaygan. Ölçovlar: [PERFORMANCE.md](PERFORMANCE.md).

**Nega int8 (kvantlangan) model standart emas?**

Ölçab körildi. int8 nusxa ~330 MB kam xotira oladi va ~1.5 barobar tez indekslaydi, lekin qidiruv sifati pasaydi: MRR 0.542 dan 0.416 ga tuşdi, «pul ötkazmalari» sörovida mos sahifa 1-örindan 11-öringa tuşdi. Qidiruv ilovasi uçun sifat muhimroq, şuning uçun standart — töliq aniqlikdagi model. Xotira juda tanqis bölsa, int8 bitta sozlama bilan yoqiladi (`EMBEDDING_ONNX_FILE`).

**Nega tokenizator `tokenizers` (Hugging Face) emas, SentencePiece?**

Ikkalasi bir xil tokenlarni beradi (2038 parçadan 2036 tasida aynan bir xil, qolgan ikkitasida bitta söz boşqaça bölingan), lekin `tokenizer.json` ni yuklaş ~280 MB RAM oladi, modelning asl `sentencepiece.bpe.model` fayli esa ~50 MB. Bu har bir jarayonda (web va worker) ~230 MB tejaydi. XLM-RoBERTa luğatida SentencePiece id'lari bittaga siljigan (`<s>`=0, `<pad>`=1, `</s>`=2, `<unk>`=3) — `XlmrTokenizer` şuni hisobga oladi va bu testda tekşiriladi.

**Model internetga murojaat qiladimi?**

Faqat birinçi işga tuşişda: model fayllari Hugging Face'dan aniq commit böyiça (`EMBEDDING_MODEL_REVISION`) bir marta yuklab olinadi va `hf_cache` volume'ida saqlanadi. Keyin `HF_HUB_OFFLINE=1` bilan ilova internetga umuman çiqmaydi. ONNX Runtime'ning yangi versiyalarida foydalaniş telemetriyasi bor (Microsoft serveriga). U `ORT_DISABLE_TELEMETRY=1` bilan öçirilgan (kodda ham, Docker image'da ham).

## 3. Matn, alifbo va chunking

**PDF'lardagi har xil yozuvlar (eski lotin, kirill, yangi alifbo) qanday işlaydi?**

Barça matn modelga berişdan oldin bitta körinişga — model eng köp körgan klassik lotin yozuviga keltiriladi (`prepare_for_embedding`):

| Kiriş | Modelga boradi |
|---|---|
| `oʻzbek`, `o‘zbek`, `o’zbek` (har xil apostrof) | `o'zbek` |
| `ўзбек` (özbek kirill) | `o'zbek` |
| `özbek`, `şahar`, `çiqdi`, `toğ` (yangi alifbo, 2026) | `o'zbek`, `shahar`, `chiqdi`, `tog'` |

Bir xil funksiya **ham parçaga, ham sörovga** qöllanadi. Şuning uçun sörov qaysi yozuvda yozilgani va PDF qaysi yozuvda ekani muhim emas: «Iş haqi», «Ish haqi» va «Иш ҳақи» sörovlari bir xil vektorni beradi (testlarda va baholaşda tekşirilgan). Bazada va ekranda har doim **asl matn** turadi.

**Nega yangi alifboni klassik lotinga ögiramiz, aksinça emas?**

Model yangi alifbo qabul qilinişidan oldin öqitilgan: uning luğatida `Ish` bitta token, `Iş` esa `▁I` + `ş` bölaklariga bölinadi. Ölçab körildi: ögirilmagan yangi alifbodagi sörov vektori klassik yozuvdagi vektordan farq qiladi (kosinus 0.958–0.998) va tartib özgaradi (masalan, «Mehnat unumdorligini qanday aniqlaş mumkin?» sörovida birinçi mos sahifa 31-örindan 44-öringa tuşadi). Bundan ham muhimi: ögirmasak, yangi alifbodagi PDF va klassik yozuvdagi sörov (yoki aksinça) bir-biridan "uzoqlaşadi". Ögiriş 1:1 va yöqotişsiz (`Ö↔O'`, `Ğ↔G'`, `Ş↔Sh`, `Ç↔Ch`), şuning uçun ma'no özgarmaydi va barça yozuvlar bir xil natija beradi.

**Rusça matn buzilib qolmaydimi?**

Kirill transliteratsiyasi faqat matnda özbekçaga xos harflardan (ў, қ, ғ, ҳ) kamida biri bölsa qöllanadi; rusça matnda ular yöq. Yangi alifbo harflari (ö, ğ, ş, ç) esa rusça va inglizça matnda uçramaydi. Testda rusça va inglizça matn özgarmasligi tekşirilgan.

**Interfeys qaysi alifboda?**

Yangi alifboda (Ö, Ğ, Ş, Ç): "Hujjatlarni yuklaş", "Öxşaşlik", "PDF'da 5-sahifani oçiş". Kod, buyruqlar va URL'lar ASCII'da qoldirilgan (`/hujjatlar/5/ochirish/`), çunki URL'da ASCII bölmagan belgilar kodlanib ketadi va ularni teriş qiyin.

**Nega parçalarga böliş (chunking) kerak va nega 256 token?**

- Model 512 tokendan keyingi matnni kesib taşlaydi: butun sahifa bitta vektorga siğmaydi.
- Bitta vektor köp mavzuni öz içiga olsa, ma'nosi "xiralaşadi".
- Natija aniq sahifaga boğlanişi kerak, şuning uçun parça heç qaçon ikki sahifani aralaştirmaydi.

Hajm ölçab tanlangan: 200, 256 va 380 token soliştirildi, 256/50 eng yaxşi MRR berdi (0.542; 380 da 0.468, 200 da 0.301). Jadval: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parçalarga-böliş).

**Overlap (ustma-ust qism) nima uçun?**

Fikr ikki parça çegarasida bölinib qolsa, keyingi parça oldingisining oxirgi 1–2 gapidan (≤ 50 token) boşlanadi. Şunda fikr heç bölmaganda bitta parçada töliq turadi. Overlap gaplar böyiça olinadi, gap örtasidan kesilmaydi.

**Nega tokenlar soni sözlar soni bilan emas, model tokenizatori bilan sanaladi?**

Özbek tilida bir söz 1.5–2.5 token böladi va bu sözga qarab keskin farq qiladi (qöşimçalar zanjiri). Sözlar böyiça hisoblasak, ba'zi parçalar 512 tokendan oşib, oxiri kesilib qolardi.

**Eski şriftlardagi buzilgan harflar nima?**

2008-yilgi darslikda `mehnat` sözi PDF'dan `måhnat`, `chiqarish` esa `chišarish` bölib ajraldi (şrift harflarni notöğri kodlagan). Model bunday sözlarni tanimaydi. Sinovdagi PDF'larda uçragan almaştirişlar (`å→e`, `š→q`, lotin söz içidagi kirillça `е`, `о` ...) avtomatik tuzatiladi, öqib bölmaydigan bloklar (`аааа аааа`) esa indeksga kiritilmaydi.

## 4. Qidiruv va öxşaşlik foizi

**Öxşaşlik foizi qanday hisoblanadi?**

Kosinus öxşaşligi × 100. Vektorlar uzunligi 1 bölgani uçun kosinus = skalyar köpaytma. pgvector'ning `<=>` operatori kosinus masofasini (1 − cos) qaytaradi, ilova esa (1 − masofa) × 100 ni körsatadi. Misol va formula: [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#7-kosinus-öxşaşligi-va-foiz).

**Nega barça natijalar 80–90% atrofida?**

E5 modellarida ballar tor oraliqda töplanadi: sinovda 1-örin 84.5–89.3%, 100-örin ~81–83%. Foiz ehtimollik emas va "javob 85% töğri" degani emas. Uni tartib sifatida tuşuniş kerak: bitta sörov natijalarini bir-biri bilan soliştiriş töğri, turli sörovlarni esa yöq. Şu sababli "80% dan pastini körsatma" kabi qat'iy çegara qöyilmagan.

**Nega SQL'da 60 ta nomzod olinadi, 10 ta emas?**

Bitta sahifadan bir neçta ustma-ust parça çiqişi mumkin. Har bir `(hujjat, sahifa)` dan faqat eng yaqin parça qoldiriladi va bir xil matnli parçalar ham bir marta körsatiladi. Takrorlar olib taşlangandan keyin ham 10 ta natija qolişi uçun SQL 60 ta nomzod qaytaradi (`SEARCH_CANDIDATE_LIMIT`). Bu qadam natijani heç qaçon yuqoriga kötarmaydi, faqat takrorni olib taşlaydi.

**Sariq rang bilan belgilangan gap qanday tanlanadi?**

Kalit söz böyiça emas, ma'no böyiça. Indekslaş vaqtida har bir parçaning gaplari ham vektorga aylantiriladi va parça bilan birga saqlanadi (`sentence_embeddings`, `float16`). Qidiruvda 10 ta natijaning gap vektorlari bitta SQL sörov bilan olinadi va sörov vektori bilan skalyar köpaytma hisoblanadi: eng katta ballisi `<mark>` bilan belgilanadi. Şuning uçun belgilangan gapda sörovdagi sözlar bölmasligi ham mumkin.

**Nega gap vektorlari oldindan hisoblanadi?**

Avval ular har bir qidiruvda hisoblanardi: 10 ta parçadagi ~70–80 gap model orqali ötardi va javob 1.3–2.6 soniya kutardi. Endi qidiruvda model faqat **bir marta** — sörovning özi uçun çaqiriladi, gaplarni belgilaş esa bir neça mikrosoniyalik matritsa köpaytmasi. Narxi: indekslaş uzoqroq davom etadi va baza biroz kattalaşadi (ölçovlar: [PERFORMANCE.md](PERFORMANCE.md)). Indekslaş bir marta, qidiruv esa köp marta bajariladi, şuning uçun bu töğri almaşuv.

**Nega `float16`?**

Gap vektori faqat bitta parça içida "qaysi gap eng yaqin" degan savolga javob beradi. Buning uçun yarim aniqlik yetarli, joy esa ikki barobar kam ketadi. Qidiruv tartibini belgilaydigan asosiy vektorlar `float32` da (`vector(384)`).

## 5. Tezlik va resurslar

**Qidiruv qançalik tez?**

Serverdagi qidiruv (sörov embedding'i + pgvector + belgilaş) önlab millisekund. Aniq raqamlar va qanday ölçangani: [PERFORMANCE.md](PERFORMANCE.md).

**RAM qayerga ketadi?**

Bitta jarayonda: model oğirliklari (~450 MB, `float32`), SentencePiece (~50 MB), Python va Django (~60 MB). Web va worker modelni alohida yuklaydi. Indekslaş paytida worker batch uçun vaqtinçalik xotira işlatadi; ONNX Runtime'ning xotira arenasi öçirilgan, şuning uçun bu xotira batch tugagaç qaytariladi.

**Nega bir neçta web worker emas, bitta worker + 4 ta thread?**

Har bir Gunicorn jarayoni modelni alohida yuklaydi (~0.6 GB). Thread'lar esa bitta modelni bölişadi: ONNX Runtime'ning `run` metodi thread-safe va hisoblaş vaqtida GIL'ni böşatadi. Kiçik serverda `WEB_WORKERS=1`, `WEB_THREADS=4` eng tejamkor.

**Sörov keşi nima uçun?**

Bir xil sörov (masalan, misol sörovlar yoki sahifani yangilaş) modelga qayta yuborilmaydi: oxirgi 256 ta sörov vektori LRU keşda turadi. Kalit — normallaştirilgan sörov, şuning uçun «Iş haqi» va «Ish haqi» bitta yozuvni işlatadi.

## 6. Ma'lumotlar bazasi, navbat va işonçlilik

**Nega alohida vektor baza (Qdrant, FAISS) emas, pgvector?**

Hujjatlar, parçalar va vektorlar bitta tranzaksion bazada: hujjat öçirilsa parçalar `CASCADE` bilan öçadi, qayta indekslaş bitta tranzaksiyada bajariladi, zaxira nusxa bitta `pg_dump`. Alohida vektor baza bilan ikki tizimni sinxronlaş muammosi paydo bölardi, bu hajmda esa heç qanday tezlik yutuği bermasdi.

**Nega HNSW indeksi yöq?**

2032 parça × 384 ölçamda aniq (exact) qidiruv millisekundlarda bajariladi va 100% aniq. HNSW taxminiy natija beradi va yuz minglab parçadan keyin foydali böladi. Kerak bölganda bitta migratsiya bilan qöşiladi: `CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)`.

**Fon vazifalari qanday işlaydi? Nega Celery va Redis?**

Indekslaş web sörovni bloklamasligi kerak, şuning uçun u Celery worker'ida bajariladi, Redis — broker. Celery Django'da standart: `acks_late`, qayta urinişlar, warm shutdown va monitoring tayyor. Yuklaş tranzaksiyasi yakunlangaç (`transaction.on_commit`) `index_document_task.delay(id)` yuboriladi. Worker bitta jarayon (`--pool=solo --concurrency=1`): model bir marta yuklanadi va barça yadrolarni işlatadi.

**Bitta hujjat ikki marta indekslanib qolmaydimi?**

Yöq. Redis faqat xabar taşiydi, holat PostgreSQL'da. Vazifa boşida hujjatni şartli `UPDATE ... WHERE status='pending'` bilan egallaydi. Ikki xabar kelsa, faqat bittasi bu `UPDATE` da yutadi, ikkinçisi `skipped` bilan tugaydi.

**Redis öçib qolsa-çi?**

Yuklaş baribir ötadi: xabar yuborib bölmasa, xato logga yoziladi, hujjat `Kutilmoqda` holatida qoladi. Worker Redis'ga özi qayta ulanadi; işga tuşganda esa barça `pending` hujjatlarni navbatga qayta yuboradi. Redis AOF bilan işlaydi, şuning uçun navbatdagi xabarlar Redis qayta işga tuşganda ham saqlanadi.

**Worker indekslaş örtasida öçib qolsa-çi?**

`acks_late` tufayli xabar tasdiqlanmagan qoladi. Qayta işga tuşganda `requeue_interrupted_documents()` `extracting`/`indexing` holatida qolib ketgan hujjatlarni `pending` ga qaytaradi va ular yana navbatga yuboriladi. Docker'da sinab körilgan: worker indekslaş örtasida `SIGKILL` bilan öldirildi, qayta işga tuşgaç hujjat töliq indekslandi. Parçalar bitta tranzaksiyada almaştiriladi, şuning uçun qidiruv yarim indekslangan hujjatni heç qaçon körmaydi.

**Embedding modeli almaştirilsa, eski vektorlar nima böladi?**

Har bir hujjatda u qaysi model bilan indekslangani saqlanadi (`embedding_model`, masalan `intfloat/multilingual-e5-small@614241f622f5:onnx/model.onnx`). Worker işga tuşganda boşqa model bilan indekslangan hujjatlarni avtomatik qayta navbatga qöyadi (`requeue_outdated_documents`). Turli modellarning vektorlari aralaşib, qidiruv jimgina buzilib qolmaydi.

**Indekslaş paytida hujjat öçirilsa-çi?**

Holat `save()` bilan emas, `UPDATE ... WHERE id = ...` bilan yangilanadi. Öçirilgan hujjat uçun 0 qator yangilanadi, worker buni sezib işni töxtatadi. `save()` işlatilganda u öçirilgan qatorni qayta yaratib qöyişi mumkin edi.

**Bir xil fayl bir vaqtda ikki marta yuklansa-çi?**

SHA-256 tekşiriladi, `sha256` ustunida esa `UNIQUE` çeklovi bor. Ikki sörov bir vaqtda kelsa ham, ikkinçisi baza darajasida rad etiladi va diskdagi fayl öçiriladi.

## 7. Xavfsizlik

**Yuklangan fayllar qanday tekşiriladi?**

Kengaytma, brauzer yuborgan MIME turi, faylning birinçi baytlaridagi `%PDF-` imzosi (MIME'ga işonib qolmaslik uçun), hajm, PyMuPDF bilan oçilişi, parol yöqligi va sahifalar soni. Fayl diskka tasodifiy UUID nom bilan yoziladi: foydalanuvçi bergan nom diskda işlatilmaydi, şuning uçun `../../` kabi hujumlar imkonsiz.

**PDF qanday beriladi?**

`MEDIA_URL` orqali oçiq emas: faqat `/hujjatlar/<id>/pdf/` view'i bazadagi `id` böyiça faylni qaytaradi. Brauzer PDF'ni `#page=N` bilan kerakli sahifada oçadi.

**Production'da nima qilingan?**

Caddy HTTPS sertifikatini avtomatik oladi, Django porti taşqariga oçilmaydi, `.env` `600` huquqlari bilan yaratiladi va maxfiy kalit tasodifiy generatsiya qilinadi. Ilova konteynerda root bölmagan foydalanuvçi nomidan işlaydi. Autentifikatsiya yöq (topşiriq şarti); oçiq internetda Caddy'ning `basic_auth` bloki yoki VPN tavsiya etiladi ([LIMITATIONS.md](LIMITATIONS.md)).

## 8. Testlar va sifatni ölçaş

**Testlar 470 MB modelsiz qanday işlaydi?**

`conftest.py` dagi `FakeEmbeddingService` haqiqiy `EmbeddingService` dan meros oladi va faqat neyron tarmoq çaqiruvini deterministik "sözlar xeşi" vektoriga almaştiradi. Prefikslar, normallaştiriş, batch, keş va qidiruv mantiqi haqiqiy kod bilan tekşiriladi. Haqiqiy model bilan integratsiya testlari alohida (`RUN_MODEL_TESTS=1`).

**Nega testlar SQLite'da emas, PostgreSQL'da?**

Vektor qidiruvi (`<=>`), şartli `UPDATE` bilan hujjatni egallaş va `CASCADE` aynan PostgreSQL xatti-harakatiga boğliq. SQLite'da ötgan test production'dagi xatoni körsatmaydi.

**Qidiruv sifati qanday ölçanadi?**

7 ta sörov uçun haqiqatan ham mos sahifalar PDF'larni öqib, qölda belgilangan (`docs/evaluation/gold.json`). `evaluate_search --gold` har bir sörov uçun birinçi mos natija örnini topadi va MRR (Mean Reciprocal Rank) hisoblaydi: har bir sörov uçun 1 / örin, söng örtaçasi. Bu raqam sozlamalarni (parça hajmi, fp32 va int8 model) soliştirişda işlatilgan.

**Tizim qaysi sörovlarda yomon işlaydi?**

Sinonimlarda («maoş» sörovida mos sahifa 115-örinda: kiçik model "maoş" va "iş haqi"ni boğlamaydi), "nazorat savollari" röyxatlari köp mavzu sözi bilan yuqoriga çiqib qolganda, jadval va formulalarda. Töliq tahlil: README va [LIMITATIONS.md](LIMITATIONS.md).

## 9. Masştablaş va keyingi qadamlar

**Hujjatlar 1000 barobar köpaysa nima qilinadi?**

1. pgvector'ga HNSW indeksi (qidiruv millisekundlarda qoladi, natija taxminiy böladi).
2. Bir neçta worker (`docker compose up -d --scale worker=N`, yoki boşqa serverlarda bitta Redis'ga ulangan worker'lar) — hujjatni egallaş şartli `UPDATE` bilan himoyalangan; buning uçun uzilib qolgan hujjatlarni aniqlaşga "heartbeat" ustuni qöşiş kerak.
3. GPU yoki OpenVINO bilan tezroq embedding; vektorlar uçun `halfvec` (ikki barobar kam joy).
4. Web va worker'ni alohida serverlarga ajratiş (kod bunga tayyor: ular faqat baza orqali boğlangan).

**Sifatni qanday oşiriş mumkin?**

- Hybrid qidiruv: PostgreSQL full-text + vektor natijalarini RRF bilan birlaştiriş (aniq atama, raqam va qisqartmalar uçun).
- Cross-encoder bilan qayta tartiblaş (re-ranking) — sifat oşadi, CPU'da sörov 1–3 soniya uzayadi.
- Kattaroq model (`multilingual-e5-base/large`, `bge-m3`) yoki öz hujjatlarida fine-tuning.
- Skanerlangan PDF'lar uçun Tesseract OCR (`uzb`, `uzb_cyrl`).
