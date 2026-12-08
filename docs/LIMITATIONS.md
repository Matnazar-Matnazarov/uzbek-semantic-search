# Çeklovlar va ularni yaxşilaş yöllari

Bu hujjatda tizim qaysi holatlarda yaxşi işlamasligi va buni qanday yaxşilaş mumkinligi oçiq yozilgan. Real hujjatlardagi sinovda kuzatilgan holatlar README'ning "Sinov natijalari" bölimida keltirilgan.

## 1. Skanerlangan PDF'lar (OCR yöq)

**Muammo.** Ilova faqat PDF içidagi matn qatlamini öqiydi. Skanerlangan (rasm körinişidagi) hujjatda matn qatlami bölmaydi.

**Hozirgi xatti-harakat.** Bunday hujjat "tayyor" deb körsatilmaydi: u `Xatolik` holatiga ötadi va "hujjat skanerlangan (rasm) körinişida. OCR hozirça qöllab-quvvatlanmaydi" degan xabar çiqadi. Agar hujjatning faqat ayrim sahifalari skanerlangan bölsa, matnli sahifalar indekslanadi, matnsiz sahifalar soni esa jadvalda körsatiladi.

**Yaxşilaş.** Oçiq manbali Tesseract (`tesseract-ocr` va `tesseract-ocr-uzb`, `tesseract-ocr-uzb-cyrl` til paketlari) integratsiya qilinişi mumkin:
1. `Dockerfile` ga `apt-get install tesseract-ocr tesseract-ocr-uzb tesseract-ocr-uzb-cyrl` qöşiş;
2. `pdf_extraction.extract_pages()` da matnsiz, lekin rasmli sahifa uçun `page.get_textpage_ocr(language="uzb+uzb_cyrl", dpi=300)` (PyMuPDF'ning Tesseract integratsiyasi) çaqiriş;
3. OCR sekin (CPU'da bir sahifaga 2–5 soniya) bölgani uçun uni worker'da qoldiriş va interfeysda "OCR" belgisi bilan körsatiş.

## 2. Embedding modelining özbek tilidagi çeklovlari

**Muammo.** `multilingual-e5-small` — kiçik köp tilli model. Özbek tili uning öqitiş ma'lumotlarida ingliz yoki rus tiliga nisbatan ança kam bölgan. Natijada:
- özbek tilining boy morfologiyasi (qöşimçalar zanjiri: *hisoblanadi, hisoblaş, hisob-kitoblarida*) va sinonimlarni (*iş haqi / maoş / mehnatga haq tölaş*) katta modellar darajasida tuşunmaydi. Sinovda **«Maoş qanday şakllarda tölanadi?»** sörovida iş haqi şakllari yozilgan sahifalardan birinçisi faqat 115-örinda çiqdi: model uçun "maoş" va "iş haqi" öxşaşligi (0.809) "maoş" va "inflyatsiya" öxşaşligidan (0.811) ham past. Xuddi şu savol "iş haqi" sözi bilan berilganda kerakli sahifa 9-öringa kötariladi;
- juda qisqa sörovlarda (bitta söz) natija köproq leksik öxşaşlikka tayanadi;
- maxsus terminlar (soliq, buxgalteriya, huquq) va qisqartmalar (JŞDS, YaIM, MHXS) yaxşi tuşunilmasligi mumkin;
- öxşaşlik ballari tor oraliqda töplanadi (sinovda 1-örin 84.5–89.3%, 100-örin ~81–83%), şuning uçun mutlaq foiz emas, natijalar tartibi muhimroq.

**Yaxşilaş.**
- Kuçliroq model: `intfloat/multilingual-e5-base` yoki `-large`, `BAAI/bge-m3`. Bu migratsiya (`vector(768/1024)`) va qayta indekslaşni talab qiladi.
- **Hybrid qidiruv**: PostgreSQL full-text (`tsvector`) yoki BM25 natijalarini vektor natijalari bilan Reciprocal Rank Fusion orqali birlaştiriş. Bu aniq terminlar, raqamlar va qisqartmalar böyiça qidiruvni yaxşilaydi.
- **Re-ranking**: birinçi 30–50 nomzodni cross-encoder (masalan, `BAAI/bge-reranker-v2-m3`) bilan qayta tartiblaş. Bu sifatni sezilarli oşiradi, lekin CPU'da sörov vaqtini 1–3 soniyaga uzaytiradi.
- **Fine-tuning**: taşkilot hujjatlari asosida "savol → parça" juftliklari yiğib, modelni moslaştiriş.
- **Sörovni kengaytiriş**: soha sinonimlari luğati (*maoş → iş haqi, mehnat haqi*) bilan sörovga qöşimça variantlar qöşiş.

## 3. Sifatsiz matn ajratiş

**Muammo.** Ba'zi PDF'larda şriftlar notöğri kodlangan: matn ekranda töğri körinadi, lekin ajratib olinganda boşqa belgilar çiqadi. Sinovdagi 2008-yilgi darslikda `mehnat` → `måhnat`, `chiqarish` → `chišarish`, `?` → `Q` bölib ajratilgan, ayrim lotin sözlar içida esa kirillça `е`, `о` harflari uçragan. Boşqa PDF'larda Unicode jadvali umuman yöq şriftlar bir xil harflar zanjirini (`аааа аааа`) beradi. Bunday matnning embedding'i ma'nosiz böladi.

**Hozirgi xatti-harakat.**
- Ma'lum almaştirişlar (`å→e`, `і→h`, `š→q`, `ª→Q`, lotin söz içidagi kirillça öxşaş harflar, söz oxiridagi `Q→?`) avtomatik tuzatiladi. Tuzatiş faqat asosan lotin harflaridan iborat sözga qöllanadi, haqiqiy kirillça matnga tegilmaydi.
- Öqib bölmaydigan bloklar (takrorlanuvçi bir-ikki harf, bir harfli belgilar zanjiri) va Private Use Area belgilari indeksga kiritilmaydi.
- Boşqa, oldindan ma'lum bölmagan kodlaş xatolari aniqlanmaydi: bunday matn indekslanadi, lekin undan natija kam yoki notöğri çiqadi.

**Yaxşilaş.** Sahifa darajasida "matn sifati" körsatkiçini hisoblab (luğatdagi sözlar uluşi), past bölsa interfeysda ogohlantiriş çiqariş va bunday sahifalarni OCR'ga yönaltiriş.

## 4. Jadvallar va murakkab maket

**Muammo.**
- Jadvallar satrma-satr matnga aylanadi: ustun sarlavhasi va qiymat orasidagi boğliqlik yöqoladi. Masalan, "2024 yil | 9.8%" kabi qatorlar alohida ma'nosiz tokenlar bölib qoladi.
- Ikki ustunli maketda öqiş tartibi ba'zan buziladi (PyMuPDF `sort=True` bloklarni koordinata böyiça saralaydi, lekin murakkab maketda bu har doim ham töğri bölmaydi).
- Grafik va diagrammalardagi ma'lumot umuman olinmaydi.
- Mundarija, "nazorat savollari" va "tayanç iboralar" sahifalari köp mavzu sözlarini öz içiga oladi va turli sörovlarda mazmunli sahifalardan yuqoriga çiqadi. Sinovda «Mehnat unumdorligini qanday aniqlaş mumkin?» sörovida 1-örinni savollar röyxati egalladi, mos sahifa esa 31-örinda böldi.
- Formulalar va jadvallardan ajratilgan matn (`х х Р мин n у 5) К )4 xt ПК t`) tasodifiy sörovlarga yaqin çiqişi mumkin: «maoş» sörovining 1-natijasi aynan şunday sahifa böldi.

**Yaxşilaş.** `page.find_tables()` bilan jadvallarni ajratib, har bir qatorni "ustun nomi: qiymat" körinişida matnga aylantiriş; mundarija va savollar röyxatlarini (raqamlangan qisqa savollar, nuqta va raqamlar uluşi yuqori) aniqlab, ularning vaznini pasaytiriş yoki indeksdan çiqariş; cross-encoder bilan qayta tartiblaş.

## 5. Chunking paytida kontekst yöqolişi

**Muammo.**
- Parçalar sahifa çegarasidan ötmaydi (sahifa raqamini aniq saqlaş uçun). Sahifa oxirida boşlanib keyingi sahifada tugaydigan fikr ikkiga bölinadi.
- Parça öz bölimining sarlavhasini "bilmaydi": masalan, "3.2. Iş haqi fondi" sarlavhasi bitta parçada, mazmuni esa keyingisida bölişi mumkin.
- Gap çegaralarini aniqlaş qoidalarga asoslangan; ğayrioddiy tiniş belgilari yoki röyxatlarda xato bölişi mumkin.

**Yaxşilaş.** Har bir parçaga hujjat nomi va eng yaqin bölim sarlavhasini embedding uçun qöşiş ("contextual chunk header"); sahifalararo parçalar (`page_start`, `page_end`) bilan tajriba ötkaziş. Parça hajmi real sörovlarda ölçab tanlangan (200, 256, 380 token soliştirildi, [SEARCH_ALGORITHM.md](SEARCH_ALGORITHM.md#3-chunking-parçalarga-böliş)); boşqa turdagi hujjatlar uçun `make evaluate` bilan tajribani takrorlaş tavsiya etiladi.

## 6. Öxşaşlik foizini talqin qiliş

**Muammo.** Foiz — kosinus öxşaşligining 100 ga köpaytmasi. U "javob şu foizda töğri" degani emas. E5 modellarida hatto mavzuga aloqasiz matnlar ham 70%+ ball olişi mumkin. Şuning uçun:
- "mos natija topilmadi" holati faqat indeks böş bölganda çiqadi. Aloqasiz sörovga ham eng yaqin 10 ta parça körsatiladi, lekin ularning foizi pastroq böladi;
- turli sörovlarning foizlarini özaro soliştiriş ma'nosiz; faqat bitta sörov natijalarini bir-biri bilan soliştiriş töğri.

**Yaxşilaş.** Taşkilot sörovlarida "mos / mos emas" deb belgilangan namunalar yiğib, işonçlilik çegarasini kalibrlaş (masalan, logistik regressiya yoki izotonik regressiya bilan) va past işonçli natijalarni alohida belgilaş.

## 7. Uskuna va tezlik

**Muammo.**
- Indekslaş CPU'da bajariladi va gap vektorlari ham hisoblangani uçun parçalarning özidan bir neça barobar köp matn modeldan ötadi: 713 sahifa 7–8 daqiqa da indekslanadi (ölçovlar: [PERFORMANCE.md](PERFORMANCE.md)).
- Har bir jarayon (web va indekslaş worker'i) modelni alohida yuklaydi: web ~0.6 GB, worker indekslaş paytida ~1.05 GB gaça.
- Bir vaqtda bitta hujjat indekslanadi (bitta worker). Köp hujjat birdaniga yuklansa, ular navbat bilan qayta işlanadi.
- Birinçi işga tuşişda internet kerak (model va image'lar).

**Hozirgi holat.** Qidiruv tezligi muammo emas: model qidiruvda faqat sörov uçun bir marta çaqiriladi, javob ~20–30 ms. Oldingi versiyada (PyTorch, gaplar har qidiruvda hisoblanardi) javob 1.3–2.6 s, web xotirasi ~1.1 GB, image 2.34 GB edi.

**Yaxşilaş.**
- Xotira tanqis bölsa: int8 model (`EMBEDDING_ONNX_FILE=onnx/model_qint8_avx512_vnni.onnx`) — jarayon xotirasi ~0.6 GB dan ~0.3 GB ga tuşadi, indekslaş ~1.5 barobar tezlaşadi, lekin sinovda qidiruv sifati pasaydi (MRR 0.542 → 0.416);
- GPU yoki OpenVINO bilan indekslaşni tezlaştiriş;
- bir neçta worker (`docker compose up -d --scale worker=2`): bitta hujjatni ikki worker olmaydi (şartli `UPDATE` bilan egallaş). Lekin worker qayta işga tuşganda uzilib qolgan hujjatlarni qaytariş mantiği bitta worker uçun möljallangan, şuning uçun köp worker uçun "heartbeat" (oxirgi faollik vaqti) ustunini qöşiş kerak;
- yuz minglab parçaga yetganda pgvector'da HNSW indeksini qöşiş (`CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)`).

## 8. Boşqa çeklovlar

- **Autentifikatsiya yöq** (topşiriq şarti). Hozir saytga kira olgan istalgan foydalanuvçi hujjat yuklaşi va öçirişi mumkin. Ilovani oçiq internetga çiqarişdan oldin kirişni çeklaş tavsiya etiladi: VPN yoki `deploy/Caddyfile` ga `basic_auth` bloki (parol xeşi `docker compose exec caddy caddy hash-password` bilan olinadi):

  ```caddyfile
  basic_auth {
      admin <parol-xeshi>
  }
  ```
- **Sahifa raqami — jismoniy sahifa.** PDF'dagi tartib raqami körsatiladi; kitobga bosilgan raqam (masalan, muqova va söz boşi hisobga olinmagan) undan farq qilişi mumkin.
- **Vaqtinçalik baza xatolari.** Indekslaş paytida baza xatosi (masalan, disk tölib qolsa yoki ulaniş uzilsa) hujjatni `Xatolik` holatiga ötkazadi; worker töxtamaydi. Sabab bartaraf etilgaç, "Qayta indekslaş" tugmasini bosiş kerak: avtomatik qayta uriniş yöq.
- **Rusça va inglizça hujjatlar** ham indekslanadi va qidiriladi (model köp tilli), lekin interfeys va sinovlar özbek tiliga qaratilgan.
- **Parolli PDF'lar** qabul qilinmaydi.
