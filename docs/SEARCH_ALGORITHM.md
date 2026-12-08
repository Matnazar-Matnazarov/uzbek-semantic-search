# Qidiruv algoritmi

Bu hujjatda PDF fayldan boşlab qidiruv natijasidagi öxşaşlik foizigaça bölgan butun yöl bosqiçma-bosqiç tuşuntirilgan. Har bir bosqiç koddagi aniq modulga mos keladi.

```
PDF ─► matn ajratiş ─► normallaştiriş ─► chunking ─► "passage: " + embedding ─► pgvector
                                                                                      │
sörov ─► tekşiriş ─► normallaştiriş ─► "query: " + embedding ─► kosinus qidiruv ◄┘
                                                                         │
                                                  top 10 + öxşaşlik foizi + eng mos gap
```

## 1. PDF'dan matn ajratiş

Modul: `apps/documents/services/pdf_extraction.py` (PyMuPDF).

1. Har bir sahifa alohida öqiladi: `page.get_text("blocks", sort=True)`. Bloklar öqiş tartibida (yuqoridan pastga, çapdan öngga) saralanadi.
2. Faqat matn bloklari olinadi, rasm bloklari taşlab yuboriladi. Bitta blok içidagi satrlar bitta xatboşi deb hisoblanib, probel bilan birlaştiriladi. Xatboşilar orasida böş satr (`\n\n`) qoladi.
3. Satr oxiridagi defis bilan bölingan sözlar (`ish-\nlab`) PyMuPDF'ning `TEXT_DEHYPHENATE` bayroği bilan qayta birlaştiriladi.
4. Faqat raqamdan iborat bloklar (`12`, `- 12 -`, `xii`) sahifa raqami sifatida olib taşlanadi.
5. Köp sahifada takrorlanadigan qisqa sarlavha/pastki yozuvlar (running header/footer) aniqlanadi: sahifaning birinçi yoki oxirgi ikki bloki içida, kamida 3 ta va sahifalarning kamida yarmida uçraydigan, 120 belgidan qisqa blok (raqamlar e'tiborga olinmaydi). Bunday bloklar öçiriladi.
6. Mundarijadagi nuqta töldiruvçilar (`Inflyatsiya ......... 18`) probelga almaştiriladi.
7. **Öqib bölmaydigan bloklar taşlab yuboriladi.** Unicode jadvalisiz şriftlardan ajratilgan matn odatda bir-ikki harfning takroridan (`аааааа аааа`) yoki formulalardan qolgan bir harfli belgilar zanjiridan iborat böladi. `looks_garbled()` şunday blokni (va butun sahifa şunday bölsa, sahifani) aniqlaydi va u indeksga kirmaydi.
8. **Sahifa raqami** — PDF'dagi jismoniy sahifa tartib raqami (1 dan boşlanadi). Natijadagi "Sahifa: N" va `#page=N` havolasi aynan şu raqamni işlatadi. Kitobga bosilgan raqam (masalan, muqovadan keyin 1 dan boşlangan) bilan farq qilişi mumkin.
9. Matni yöq yoki 20 ta harf/raqamdan kam bölgan sahifa "matnsiz" hisoblanadi. Agar barça sahifalar matnsiz bölsa va ularda rasm bölsa, hujjat **skanerlangan** deb topiladi va `Xatolik` holatiga ötadi ("OCR qöllab-quvvatlanmaydi"). U jimgina "tayyor" deb belgilanmaydi. Qisman skanerlangan hujjatda matnli sahifalar indekslanadi, matnsizlar soni esa interfeysda körsatiladi.

## 2. Matnni normallaştiriş

Modul: `apps/search/services/text_normalization.py`. Aynan bir xil qoidalar **ham parçalarga, ham sörovga** qöllanadi.

| Qadam | Misol |
|---|---|
| Unicode NFC normallaştiriş | — |
| Apostroflarni birxillaştiriş: `ʻ ʼ ‘ ’ ` ´` → `'` | `özbek`, `özbek` → `özbek` |
| Boşqaruv belgilari, BOM, yumşoq defisni (`U+00AD`) olib taşlaş | `ish­haqi` → `ishhaqi` |
| Böşliqlarni (NBSP va boşqalar) bitta probelga keltiriş | — |
| Private Use Area belgilari (`U+E000–U+F8FF`, simvol şriftlari) olib taşlanadi | — |
| Eski şriftlar buzgan lotin sözlarini tuzatiş: `å→e`, `і→h`, `š→q`, `ª→Q` va lotin söz içidagi kirillça öxşaş harflar (`е`, `о`, `р`, `с` ...) | `måhnat` → `mehnat`, `chišarish` → `chiqarish` |
| Xuddi şu şriftlarda `?` örniga çiqqan `Q` tiklanadi (faqat kiçik harfdan keyin, söz oxirida) | `to'lanadiQ` → `to'lanadi?` |
| Özbek kirill matnini lotinga ögiriş (faqat ў, қ, ғ, ҳ harflaridan kamida biri bölsa) | `иш ҳақи` → `ish haqi` |
| Yangi alifbo (2026) harflarini klassik lotinga ögiriş: `ö→o'`, `ğ→g'`, `ş→sh`, `ç→ch` (katta harflar ham; `ō` va `ș` variantlari ham qabul qilinadi) | `Iş haqi` → `Ish haqi`, `ÖZBEK` → `O'ZBEK` |

Glif tuzatiş faqat asosan lotin harflaridan iborat sözga qöllanadi: haqiqiy kirillça sözlarga tegilmaydi. Bu qoidalar sinovdagi real PDF'larda uçragan xatolar asosida qöşilgan (masalan, 2008-yilgi darslikda `mehnat` sözi `måhnat` bölib ajratilgan edi).

**Nega hammasi klassik lotinga keltiriladi?** PDF'lar uç xil yozuvda bölişi mumkin: klassik lotin (1995), kirill va 2026-yilgi yangi alifbo. Model klassik lotin va kirill matnlarida öqitilgan, yangi alifbo esa undan keyin qabul qilingan: model luğatida `Ish` bitta token, `Iş` esa `▁I` + `ş` bölaklariga bölinadi. Barça yozuvlar bitta körinişga keltirilgani uçun «Iş haqi», «Ish haqi» va «Иш ҳақи» sörovlari aynan bir xil vektor va bir xil natija beradi (`test_classic_reformed_and_cyrillic_spellings_reach_the_model_identically`, `test_reformed_alphabet_query_gets_the_classic_vector` testlari va baholaşda tekşirilgan).

Transliteratsiya rasmiy lotin alifbosi qoidalariga asoslangan (`ш→sh`, `ч→ch`, `ў→o'`, `ғ→g'`, `қ→q`, `ҳ→h`, `ё→yo`, `ю→yu`, `я→ya`, söz boşida va unlidan keyin `е→ye`, `ц→ts`, `ъ→'`). Rusça matnda bu harflar bölmaydi, şuning uçun unga tegilmaydi. Bazada va ekranda **asl matn** saqlanadi; transliteratsiya faqat modelga beriladigan nusxaga qöllanadi.

## 3. Chunking (parçalarga böliş)

Modul: `apps/search/services/chunking.py`.

Boşlanğiç parametrlar (`.env` orqali özgartiriladi):

| Parametr | Qiymat | Ma'nosi |
|---|---|---|
| `CHUNK_MAX_TOKENS` | 256 | Parçaning eng katta uzunligi (model tokenlarida) |
| `CHUNK_OVERLAP_TOKENS` | 50 | Keyingi parça boşida takrorlanadigan qism |
| `CHUNK_MIN_TOKENS` | 25 | Bundan qisqa "dum" oldingi parçaga qöşiladi |

Algoritm (har bir sahifa uçun alohida):

1. Matn xatboşilarga (`\n\n`), xatboşilar esa gaplarga bölinadi. Gap oxiri: `.`, `!`, `?`, `…` dan keyin probel va katta harf/raqam/qöştirnoq. `2024 y.`, `va h.k.`, `5 mln.` kabi qisqartmalardan keyin va 3 sözdan qisqa bölaklardan keyin gap bölinmaydi.
2. Har bir gapning uzunligi **modelning öz tokenizatori** (SentencePiece) bilan sanaladi, maxsus tokenlarsiz (`EmbeddingService.count_tokens`).
3. Gaplar ketma-ket parçaga qöşiladi. Keyingi gap 256 tokendan oşirib yuborsa, joriy parça yopiladi.
4. Yangi parça oldingi parçaning oxirgi gaplari bilan boşlanadi (jami ≤ 50 token) — bu **overlap**. Overlap gaplar böyiça olinadi, gap örtasidan kesilmaydi.
5. 256 tokendan uzun yagona "gap" (masalan, jadval satrlari) sözlar böyiça bölaklarga ajratiladi.
6. Sahifaning oxirgi parçasidagi yangi qism 25 tokendan kam bölsa, u alohida vektor bölmaydi va oldingi parçaga qöşiladi (umumiy çegara 480 token).
7. Parça heç qaçon ikki sahifani birlaştirmaydi, şuning uçun har bir parçaning aniq `page_number` qiymati bor.

**Nega 256/50?** multilingual-e5 kirişni 512 tokenda kesadi, şuning uçun parça bundan qisqa bölişi şart. Aniq qiymat real hujjatlarda tajriba bilan tanlangan: 7 ta PDF (713 sahifa) uç xil sozlama bilan qayta indekslandi va qölda belgilangan mos sahifalar böyiça baholandi (`evaluate_search --gold`):

| Parça / overlap (token) | Parçalar soni | MRR | Top-10 dagi mos natijalar (7 sörov, jami) |
|---|---|---|---|
| 380 / 60 | 1450 | 0.468 | 8 |
| **256 / 50** | 2032 | **0.542** | 10 |
| 200 / 40 | 2569 | 0.301 | 14 |

Uzun parça (380) bir neçta mavzuni aralaştirib, vektorni "xiralaştiradi". Juda qisqa parça (200) köproq mos parça topadi, lekin kontekst yetişmagani uçun ularni pastroq öringa qöyadi. 256 token özbekça matnda taxminan bitta xatboşiga teng. 50 token ~1–2 gap. Baholaş töplami kiçik (7 ta sörov), şuning uçun bu natija şu hujjatlar uçun töğri; boşqa turdagi hujjatlar uçun tajribani takrorlaş tavsiya etiladi ([TESTING.md](TESTING.md)).

## 4. E5 prefikslari va embedding

Modul: `apps/search/services/embedding.py`.

E5 modellari ikki xil matn turini farqlaş bilan öqitilgan, şuning uçun prefikslar majburiy:

```
parça:  "passage: Xodimning oylik mehnat haqi ishlagan vaqti va ... aniqlanadi."
sörov:  "query: ish haqi qanday hisoblanadi"
```

Prefikssiz yoki notöğri prefiks bilan model sifati sezilarli pasayadi. Bu `test_embedding.py` va `test_indexing.py` testlarida tekşiriladi.

Vektor qanday hosil böladi:

1. Matn normallaştiriladi (2-bölim) va prefiks qöşiladi.
2. SentencePiece matnni tokenlarga böladi; boşiga `<s>`, oxiriga `</s>` qöyiladi, 512 tokendan uzuni kesiladi.
3. ONNX Runtime transformer'ni işga tuşiradi: har bir token uçun 384 ölçamli vektor.
4. **Mean pooling:** padding'dan taşqari barça token vektorlarining örtaçasi.
5. **L2 normallaştiriş:** vektor uzunligi 1 ga keltiriladi (‖v‖ = 1), şuning uçun kosinus öxşaşligi = skalyar köpaytma.

Natija: 384 ölçamli `float32` vektor. Bu `sentence-transformers` kutubxonasi şu model uçun bajaradigan amallarning aynan özi (PyTorch vektorlari bilan kosinus 1.0000).

- Parçalar 16 tadan **batch** bilan kodlanadi (`EMBEDDING_BATCH_SIZE`). Matnlar uzunligi böyiça saralanadi (eng uzunidan): bir batch içida uzunliklar yaqin, padding uçun behuda hisob kam. Natija kiriş tartibida qaytariladi. Har batchdan keyin interfeysdagi indekslaş foizi yangilanadi.
- Model har bir jarayonda bir marta yuklanadi. Sörov vektorlari LRU keşda (256 ta) saqlanadi; keş kaliti normallaştirilgan sörov.

## 5. Vektorlarni saqlaş

Modul: `apps/documents/models.py`, `apps/documents/services/indexing.py`.

Har bir parça `documents_documentchunk` jadvaliga yoziladi: `document_id`, `page_number`, `chunk_index`, asl `text`, `token_count`, `embedding vector(384)` va `sentence_embeddings` (parça gaplarining vektorlari, `float16` baytlar, 6-bölimga qarang). Barça parçalar bitta tranzaksiyada `bulk_create` bilan yoziladi va hujjat holati şu tranzaksiyaning özida `ready` böladi.

Gap vektorlari parça vektorlari bilan **bitta ötişda** hisoblanadi: barça parçalar va hujjatdagi takrorlanmas gaplar bitta röyxat qilib `embed_passages` ga beriladi. Overlap tufayli bir gap ikki parçada uçraydi, lekin u bir marta hisoblanadi.

## 6. Qidiruv

Modul: `apps/search/services/semantic_search.py`.

1. **Tekşiriş.** Sörov 2–500 belgi bölişi va kamida bitta harf yoki raqamga ega bölişi kerak. Probellar va apostroflar normallaştiriladi.
2. **Sörov embedding'i.** `"query: " + so'rov` → normallangan vektor **q**.
3. **SQL.** pgvector'ning kosinus masofasi operatori bilan aniq (exact) qidiruv:

   ```sql
   SELECT c.id, c.page_number, c.text, d.original_filename,
          c.embedding <=> :q AS distance
   FROM documents_documentchunk c
   JOIN documents_document d ON d.id = c.document_id
   WHERE d.status = 'ready'
   ORDER BY distance, c.id
   LIMIT 60;
   ```

   `WHERE d.status = 'ready'` sababli indekslanayotgan yoki qayta indekslaş navbatidagi hujjatlar qidiruvga aralaşmaydi.
4. **Takrorlarni birlaştiriş.** Nomzodlar tartibi saqlangan holda körib çiqiladi. Bitta `(hujjat, sahifa)` juftligidan faqat birinçi (eng yaqin) parça olinadi. Matni aynan bir xil parçalar (masalan, ikki hujjatdagi bir xil bölim) ham bir marta körsatiladi. Bu qadam heç qaçon natijani yuqoriroq öringa kötarmaydi, faqat takrorni olib taşlaydi.
5. **Top 10.** Birinçi 10 ta natija olinadi (`SEARCH_RESULT_LIMIT`), öxşaşlik kamayiş tartibida.
6. **Eng mos gapni belgilaş.** 10 ta natijaning oldindan saqlangan gap vektorlari bitta SQL sörov bilan olinadi. Har bir parça uçun `gap_vektorlari @ q` hisoblanadi va eng katta ballisi `<mark>` bilan belgilanadi. Model bu qadamda **çaqirilmaydi**: bu bir neça mikrosoniyalik matritsa köpaytmasi. Bu kalit söz qidiruvi emas: belgilangan gapda sörovdagi sözlar bölmasligi mumkin. Parçada gap vektorlari bölmasa (masalan, eski versiyada indekslangan) yoki gaplar soni mos kelmasa, natija belgilaşsiz körsatiladi.

   Nega oldindan? Avval gaplar har bir qidiruvda model orqali ötkazilardi (~70–80 gap) va javob 1.3–2.6 soniya kutardi. Endi qidiruvda model faqat sörov uçun bir marta işlaydi ([PERFORMANCE.md](PERFORMANCE.md)).

## 7. Kosinus öxşaşligi va foiz

### Formula

Ikki vektor **A** va **B** uçun:

$$
\cos(\mathbf{A}, \mathbf{B}) = \frac{\mathbf{A} \cdot \mathbf{B}}{\lVert \mathbf{A} \rVert \, \lVert \mathbf{B} \rVert}
= \frac{\sum_{i=1}^{n} A_i B_i}{\sqrt{\sum_{i=1}^{n} A_i^2}\,\sqrt{\sum_{i=1}^{n} B_i^2}}
$$

Vektorlar normallangan (‖A‖ = ‖B‖ = 1) bölgani uçun bu oddiy skalyar köpaytmaga teng: cos(A, B) = A · B.

pgvector'ning `<=>` operatori **kosinus masofasini** qaytaradi:

$$
d(\mathbf{A}, \mathbf{B}) = 1 - \cos(\mathbf{A}, \mathbf{B})
$$

Ilovada:

$$
\text{öxşaşlik} = 1 - d, \qquad \text{öxşaşlik foizi} = \text{öxşaşlik} \times 100
$$

Foiz bir xonagaça yaxlitlanadi. **Heç qanday qöşimça masştablaş, "kuçaytiriş" yoki sun'iy işonç foizi qöllanmaydi.** Ekranda körsatilgan son — bazadagi kosinus öxşaşligining aynan özi (`test_similarity_is_plain_cosine_similarity` testi buni NumPy bilan alohida hisoblab tekşiradi).

### Sodda sonli misol

Tasavvur qilaylik, vektorlar 3 ölçamli (haqiqatda 384):

- sörov: **q** = (0.6, 0.8, 0.0) → ‖q‖ = √(0.36 + 0.64) = 1
- 1-parça: **p₁** = (0.8, 0.6, 0.0) → ‖p₁‖ = 1
- 2-parça: **p₂** = (0.0, 0.6, 0.8) → ‖p₂‖ = 1

Hisob:

- cos(q, p₁) = 0.6·0.8 + 0.8·0.6 + 0·0 = 0.48 + 0.48 = **0.96** → masofa 0.04 → **96.0%**
- cos(q, p₂) = 0.6·0 + 0.8·0.6 + 0·0.8 = **0.48** → masofa 0.52 → **48.0%**

Natijalar tartibi: 1-parça (96.0%), keyin 2-parça (48.0%).

### Foizni qanday tuşuniş kerak

- Öxşaşlik foizi **ehtimollik emas** va "javob 85% töğri" degan ma'noni bermaydi. U faqat sörov va parça vektorlarining modeldagi yönalişlari qançalik yaqinligini körsatadi.
- E5 modellarida ballar tor oraliqda töplanadi. Sinovdagi 10 ta sörovda 1-örindagi natija 84.5–89.3%, 10-örindagi 83.1–86.6%, 100-örindagi esa taxminan 81–83% oldi. Ya'ni mos va mos bölmagan parça orasidagi farq bir neça foiz punkti. Şuning uçun **mutlaq qiymatdan köra natijalar orasidagi farq va tartib muhimroq**. Haqiqiy sörovlardagi qiymatlar README'dagi natijalar bölimida keltirilgan.
- Şu sababli qat'iy çegara (masalan, "80% dan pastini körsatma") qöyilmagan: bu çegara sörov uzunligi va mavzuga qarab özgaradi va foydali natijalarni yaşirib qöyişi mumkin. Har doim eng yaqin 10 ta natija tartib bilan körsatiladi.
- Foizni boşqa körinişga keltiriş (masalan, min-max masştablaş) natijalarni çiroyliroq körsatardi, lekin u har bir sörovda boşqaça ma'noga ega bölib qolardi va soxta aniqlik taassurotini berardi. Şuning uçun xom kosinus qiymati tanlangan.
