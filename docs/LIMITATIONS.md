# Cheklovlar va ularni yaxshilash yo'llari

Bu hujjatda tizim qaysi holatlarda yaxshi ishlamasligi va buni qanday yaxshilash mumkinligi ochiq yozilgan. Real hujjatlardagi sinovda kuzatilgan holatlar README'ning "Sinov natijalari" bo'limida keltirilgan.

## 1. Skanerlangan PDF'lar (OCR yo'q)

**Muammo.** Ilova faqat PDF ichidagi matn qatlamini o'qiydi. Skanerlangan (rasm ko'rinishidagi) hujjatda matn qatlami bo'lmaydi.

**Hozirgi xatti-harakat.** Bunday hujjat "tayyor" deb ko'rsatilmaydi: u `Xatolik` holatiga o'tadi va "hujjat skanerlangan (rasm) ko'rinishida. OCR hozircha qo'llab-quvvatlanmaydi" degan xabar chiqadi. Agar hujjatning faqat ayrim sahifalari skanerlangan bo'lsa, matnli sahifalar indekslanadi, matnsiz sahifalar soni esa jadvalda ko'rsatiladi.

**Yaxshilash.** Ochiq manbali Tesseract (`tesseract-ocr` va `tesseract-ocr-uzb`, `tesseract-ocr-uzb-cyrl` til paketlari) integratsiya qilinishi mumkin:
1. `Dockerfile` ga `apt-get install tesseract-ocr tesseract-ocr-uzb tesseract-ocr-uzb-cyrl` qo'shish;
2. `pdf_extraction.extract_pages()` da matnsiz, lekin rasmli sahifa uchun `page.get_textpage_ocr(language="uzb+uzb_cyrl", dpi=300)` (PyMuPDF'ning Tesseract integratsiyasi) chaqirish;
3. OCR sekin (CPU'da bir sahifaga 2–5 soniya) bo'lgani uchun uni worker'da qoldirish va interfeysda "OCR" belgisi bilan ko'rsatish.

## 2. Embedding modelining o'zbek tilidagi cheklovlari

**Muammo.** `multilingual-e5-small` — kichik ko'p tilli model. O'zbek tili uning o'qitish ma'lumotlarida ingliz yoki rus tiliga nisbatan ancha kam bo'lgan. Natijada:
- o'zbek tilining boy morfologiyasi (qo'shimchalar zanjiri: *hisoblanadi, hisoblash, hisob-kitoblarida*) va sinonimlarni (*ish haqi / maosh / mehnatga haq to'lash*) katta modellar darajasida tushunmaydi. Sinovda **«Maosh qanday shakllarda to'lanadi?»** so'rovida ish haqi shakllari yozilgan sahifalardan birinchisi faqat 115-o'rinda chiqdi: model uchun "maosh" va "ish haqi" o'xshashligi (0.809) "maosh" va "inflyatsiya" o'xshashligidan (0.811) ham past. Xuddi shu savol "ish haqi" so'zi bilan berilganda kerakli sahifa 9-o'ringa ko'tariladi;
- juda qisqa so'rovlarda (bitta so'z) natija ko'proq leksik o'xshashlikka tayanadi;
- maxsus terminlar (soliq, buxgalteriya, huquq) va qisqartmalar (JShDS, YaIM, MHXS) yaxshi tushunilmasligi mumkin;
- o'xshashlik ballari tor oraliqda to'planadi (sinovda 1-o'rin 84.5–89.3%, 100-o'rin ~81–83%), shuning uchun mutlaq foiz emas, natijalar tartibi muhimroq.

**Yaxshilash.**
- Kuchliroq model: `intfloat/multilingual-e5-base` yoki `-large`, `BAAI/bge-m3`. Bu migratsiya (`vector(768/1024)`) va qayta indekslashni talab qiladi.
- **Hybrid qidiruv**: PostgreSQL full-text (`tsvector`) yoki BM25 natijalarini vektor natijalari bilan Reciprocal Rank Fusion orqali birlashtirish. Bu aniq terminlar, raqamlar va qisqartmalar bo'yicha qidiruvni yaxshilaydi.
- **Re-ranking**: birinchi 30–50 nomzodni cross-encoder (masalan, `BAAI/bge-reranker-v2-m3`) bilan qayta tartiblash. Bu sifatni sezilarli oshiradi, lekin CPU'da so'rov vaqtini 1–3 soniyaga uzaytiradi.
- **Fine-tuning**: tashkilot hujjatlari asosida "savol → parcha" juftliklari yig'ib, modelni moslashtirish.
- **So'rovni kengaytirish**: soha sinonimlari lug'ati (*maosh → ish haqi, mehnat haqi*) bilan so'rovga qo'shimcha variantlar qo'shish.

## 3. Sifatsiz matn ajratish

**Muammo.** Ba'zi PDF'larda shriftlar noto'g'ri kodlangan: matn ekranda to'g'ri ko'rinadi, lekin ajratib olinganda boshqa belgilar chiqadi. Sinovdagi 2008-yilgi darslikda `mehnat` → `måhnat`, `chiqarish` → `chišarish`, `?` → `Q` bo'lib ajratilgan, ayrim lotin so'zlar ichida esa kirillcha `е`, `о` harflari uchragan. Boshqa PDF'larda Unicode jadvali umuman yo'q shriftlar bir xil harflar zanjirini (`аааа аааа`) beradi. Bunday matnning embedding'i ma'nosiz bo'ladi.

**Hozirgi xatti-harakat.**
- Ma'lum almashtirishlar (`å→e`, `і→h`, `š→q`, `ª→Q`, lotin so'z ichidagi kirillcha o'xshash harflar, so'z oxiridagi `Q→?`) avtomatik tuzatiladi. Tuzatish faqat asosan lotin harflaridan iborat so'zga qo'llanadi, haqiqiy kirillcha matnga tegilmaydi.
- O'qib bo'lmaydigan bloklar (takrorlanuvchi bir-ikki harf, bir harfli belgilar zanjiri) va Private Use Area belgilari indeksga kiritilmaydi.
- Boshqa, oldindan ma'lum bo'lmagan kodlash xatolari aniqlanmaydi: bunday matn indekslanadi, lekin undan natija kam yoki noto'g'ri chiqadi.

**Yaxshilash.** Sahifa darajasida "matn sifati" ko'rsatkichini hisoblab (lug'atdagi so'zlar ulushi), past bo'lsa interfeysda ogohlantirish chiqarish va bunday sahifalarni OCR'ga yo'naltirish.

## 4. Jadvallar va murakkab maket

**Muammo.**
- Jadvallar satrma-satr matnga aylanadi: ustun sarlavhasi va qiymat orasidagi bog'liqlik yo'qoladi. Masalan, "2024 yil | 9.8%" kabi qatorlar alohida ma'nosiz tokenlar bo'lib qoladi.
- Ikki ustunli maketda o'qish tartibi ba'zan buziladi (PyMuPDF `sort=True` bloklarni koordinata bo'yicha saralaydi, lekin murakkab maketda bu har doim ham to'g'ri bo'lmaydi).
- Grafik va diagrammalardagi ma'lumot umuman olinmaydi.
- Mundarija, "nazorat savollari" va "tayanch iboralar" sahifalari ko'p mavzu so'zlarini o'z ichiga oladi va turli so'rovlarda mazmunli sahifalardan yuqoriga chiqadi. Sinovda «Mehnat unumdorligini qanday aniqlash mumkin?» so'rovida 1-o'rinni savollar ro'yxati egalladi, mos sahifa esa 31-o'rinda bo'ldi.
- Formulalar va jadvallardan ajratilgan matn (`х х Р мин n у 5) К )4 xt ПК t`) tasodifiy so'rovlarga yaqin chiqishi mumkin: «maosh» so'rovining 1-natijasi aynan shunday sahifa bo'ldi.

**Yaxshilash.** `page.find_tables()` bilan jadvallarni ajratib, har bir qatorni "ustun nomi: qiymat" ko'rinishida matnga aylantirish; mundarija va savollar ro'yxatlarini (raqamlangan qisqa savollar, nuqta va raqamlar ulushi yuqori) aniqlab, ularning vaznini pasaytirish yoki indeksdan chiqarish; cross-encoder bilan qayta tartiblash.

## 5. Chunking paytida kontekst yo'qolishi

**Muammo.**
- Parchalar sahifa chegarasidan o'tmaydi (sahifa raqamini aniq saqlash uchun). Sahifa oxirida boshlanib keyingi sahifada tugaydigan fikr ikkiga bo'linadi.
- Parcha o'z bo'limining sarlavhasini "bilmaydi": masalan, "3.2. Ish haqi fondi" sarlavhasi bitta parchada, mazmuni esa keyingisida bo'lishi mumkin.
- Gap chegaralarini aniqlash qoidalarga asoslangan; g'ayrioddiy tinish belgilari yoki ro'yxatlarda xato bo'lishi mumkin.

**Yaxshilash.** Har bir parchaga hujjat nomi va eng yaqin bo'lim sarlavhasini embedding uchun qo'shish ("contextual chunk header"); sahifalararo parchalar (`page_start`, `page_end`) bilan tajriba o'tkazish. Parcha hajmi real so'rovlarda o'lchab tanlangan (200, 256, 380 token solishtirildi, [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parchalarga-bolish)); boshqa turdagi hujjatlar uchun `make evaluate` bilan tajribani takrorlash tavsiya etiladi.

## 6. O'xshashlik foizini talqin qilish

**Muammo.** Foiz — kosinus o'xshashligining 100 ga ko'paytmasi. U "javob shu foizda to'g'ri" degani emas. E5 modellarida hatto mavzuga aloqasiz matnlar ham 70%+ ball olishi mumkin. Shuning uchun:
- "mos natija topilmadi" holati faqat indeks bo'sh bo'lganda chiqadi. Aloqasiz so'rovga ham eng yaqin 10 ta parcha ko'rsatiladi, lekin ularning foizi pastroq bo'ladi;
- turli so'rovlarning foizlarini o'zaro solishtirish ma'nosiz; faqat bitta so'rov natijalarini bir-biri bilan solishtirish to'g'ri.

**Yaxshilash.** Tashkilot so'rovlarida "mos / mos emas" deb belgilangan namunalar yig'ib, ishonchlilik chegarasini kalibrlash (masalan, logistik regressiya yoki izotonik regressiya bilan) va past ishonchli natijalarni alohida belgilash.

## 7. Uskuna va tezlik

**Muammo.**
- Indekslash CPU'da bajariladi. Tezligi protsessorga bog'liq (o'lchangan qiymatlar README'da).
- Har bir jarayon (web worker va indekslash worker'i) modelni alohida yuklaydi. O'lchangan: web ~0.7 GB, indekslash paytida worker ~1.1 GB RAM.
- Natija ichidagi eng mos gapni belgilash har so'rovda 10 ta parchaning gaplarini model orqali o'tkazadi: interfeysdagi javob vaqti 1.3–2.5 s (qidiruvning o'zi ~25 ms). Kerak bo'lmasa `SEARCH_HIGHLIGHT_SENTENCES=0`.
- Bir vaqtda bitta hujjat indekslanadi (bitta worker). Ko'p hujjat birdaniga yuklansa, ular navbat bilan qayta ishlanadi.
- Ilova Docker image'i PyTorch tufayli katta (~2.3 GB).
- Birinchi ishga tushishda internet kerak (model va image'lar).

**Yaxshilash.**
- Modelni ONNX Runtime yoki OpenVINO formatiga o'tkazish (ikki-uch barobar tezroq, image ancha kichik) yoki int8 kvantizatsiya;
- GPU bo'lsa `EMBEDDING_DEVICE=cuda` (CUDA'li PyTorch image'i bilan);
- bir nechta worker (`docker compose up -d --scale worker=2`): navbat `SKIP LOCKED` bilan himoyalangan. Lekin worker qayta ishga tushganda uzilib qolgan hujjatlarni qaytarish mantig'i bitta worker uchun mo'ljallangan, shuning uchun ko'p worker uchun "heartbeat" (oxirgi faollik vaqti) ustunini qo'shish kerak;
- yuz minglab parchaga yetganda pgvector'da HNSW indeksini qo'shish (`CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)`).

## 8. Boshqa cheklovlar

- **Autentifikatsiya yo'q** (topshiriq sharti). Hozir saytga kira olgan istalgan foydalanuvchi hujjat yuklashi va o'chirishi mumkin. Ilovani ochiq internetga chiqarishdan oldin kirishni cheklash tavsiya etiladi: VPN yoki `deploy/Caddyfile` ga `basic_auth` bloki (parol xeshi `docker compose exec caddy caddy hash-password` bilan olinadi):

  ```caddyfile
  basic_auth {
      admin <parol-xeshi>
  }
  ```
- **Sahifa raqami — jismoniy sahifa.** PDF'dagi tartib raqami ko'rsatiladi; kitobga bosilgan raqam (masalan, muqova va so'z boshi hisobga olinmagan) undan farq qilishi mumkin.
- **Ruscha va inglizcha hujjatlar** ham indekslanadi va qidiriladi (model ko'p tilli), lekin interfeys va sinovlar o'zbek tiliga qaratilgan.
- **Parolli PDF'lar** qabul qilinmaydi.
