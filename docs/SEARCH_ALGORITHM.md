# Qidiruv algoritmi

Bu hujjatda PDF fayldan boshlab qidiruv natijasidagi o'xshashlik foizigacha bo'lgan butun yo'l bosqichma-bosqich tushuntirilgan. Har bir bosqich koddagi aniq modulga mos keladi.

```
PDF ─► matn ajratish ─► normallashtirish ─► chunking ─► "passage: " + embedding ─► pgvector
                                                                                      │
so'rov ─► tekshirish ─► normallashtirish ─► "query: " + embedding ─► kosinus qidiruv ◄┘
                                                                         │
                                                  top 10 + o'xshashlik foizi + eng mos gap
```

## 1. PDF'dan matn ajratish

Modul: `apps/documents/services/pdf_extraction.py` (PyMuPDF).

1. Har bir sahifa alohida o'qiladi: `page.get_text("blocks", sort=True)`. Bloklar o'qish tartibida (yuqoridan pastga, chapdan o'ngga) saralanadi.
2. Faqat matn bloklari olinadi, rasm bloklari tashlab yuboriladi. Bitta blok ichidagi satrlar bitta xatboshi deb hisoblanib, probel bilan birlashtiriladi. Xatboshilar orasida bo'sh satr (`\n\n`) qoladi.
3. Satr oxiridagi defis bilan bo'lingan so'zlar (`ish-\nlab`) PyMuPDF'ning `TEXT_DEHYPHENATE` bayrog'i bilan qayta birlashtiriladi.
4. Faqat raqamdan iborat bloklar (`12`, `- 12 -`, `xii`) sahifa raqami sifatida olib tashlanadi.
5. Ko'p sahifada takrorlanadigan qisqa sarlavha/pastki yozuvlar (running header/footer) aniqlanadi: sahifaning birinchi yoki oxirgi ikki bloki ichida, kamida 3 ta va sahifalarning kamida yarmida uchraydigan, 120 belgidan qisqa blok (raqamlar e'tiborga olinmaydi). Bunday bloklar o'chiriladi.
6. Mundarijadagi nuqta to'ldiruvchilar (`Inflyatsiya ......... 18`) probelga almashtiriladi.
7. **O'qib bo'lmaydigan bloklar tashlab yuboriladi.** Unicode jadvalisiz shriftlardan ajratilgan matn odatda bir-ikki harfning takroridan (`аааааа аааа`) yoki formulalardan qolgan bir harfli belgilar zanjiridan iborat bo'ladi. `looks_garbled()` shunday blokni (va butun sahifa shunday bo'lsa, sahifani) aniqlaydi va u indeksga kirmaydi.
8. **Sahifa raqami** — PDF'dagi jismoniy sahifa tartib raqami (1 dan boshlanadi). Natijadagi "Sahifa: N" va `#page=N` havolasi aynan shu raqamni ishlatadi. Kitobga bosilgan raqam (masalan, muqovadan keyin 1 dan boshlangan) bilan farq qilishi mumkin.
9. Matni yo'q yoki 20 ta harf/raqamdan kam bo'lgan sahifa "matnsiz" hisoblanadi. Agar barcha sahifalar matnsiz bo'lsa va ularda rasm bo'lsa, hujjat **skanerlangan** deb topiladi va `Xatolik` holatiga o'tadi ("OCR qo'llab-quvvatlanmaydi"). U jimgina "tayyor" deb belgilanmaydi. Qisman skanerlangan hujjatda matnli sahifalar indekslanadi, matnsizlar soni esa interfeysda ko'rsatiladi.

## 2. Matnni normallashtirish

Modul: `apps/search/services/text_normalization.py`. Aynan bir xil qoidalar **ham parchalarga, ham so'rovga** qo'llanadi.

| Qadam | Misol |
|---|---|
| Unicode NFC normallashtirish | — |
| Apostroflarni birxillashtirish: `ʻ ʼ ‘ ’ ` ´` → `'` | `oʻzbek`, `o‘zbek` → `o'zbek` |
| Boshqaruv belgilari, BOM, yumshoq defisni (`U+00AD`) olib tashlash | `ish­haqi` → `ishhaqi` |
| Bo'shliqlarni (NBSP va boshqalar) bitta probelga keltirish | — |
| Private Use Area belgilari (`U+E000–U+F8FF`, simvol shriftlari) olib tashlanadi | — |
| Eski shriftlar buzgan lotin so'zlarini tuzatish: `å→e`, `і→h`, `š→q`, `ª→Q` va lotin so'z ichidagi kirillcha o'xshash harflar (`е`, `о`, `р`, `с` ...) | `måhnat` → `mehnat`, `chišarish` → `chiqarish` |
| Xuddi shu shriftlarda `?` o'rniga chiqqan `Q` tiklanadi (faqat kichik harfdan keyin, so'z oxirida) | `to'lanadiQ` → `to'lanadi?` |
| O'zbek kirill matnini lotinga o'girish (faqat ў, қ, ғ, ҳ harflaridan kamida biri bo'lsa) | `иш ҳақи` → `ish haqi` |

Glif tuzatish faqat asosan lotin harflaridan iborat so'zga qo'llanadi: haqiqiy kirillcha so'zlarga tegilmaydi. Bu qoidalar sinovdagi real PDF'larda uchragan xatolar asosida qo'shilgan (masalan, 2008-yilgi darslikda `mehnat` so'zi `måhnat` bo'lib ajratilgan edi).

Transliteratsiya rasmiy lotin alifbosi qoidalariga asoslangan (`ш→sh`, `ч→ch`, `ў→o'`, `ғ→g'`, `қ→q`, `ҳ→h`, `ё→yo`, `ю→yu`, `я→ya`, so'z boshida va unlidan keyin `е→ye`, `ц→ts`, `ъ→'`). Ruscha matnda bu harflar bo'lmaydi, shuning uchun unga tegilmaydi. Bazada va ekranda **asl matn** saqlanadi; transliteratsiya faqat modelga beriladigan nusxaga qo'llanadi.

## 3. Chunking (parchalarga bo'lish)

Modul: `apps/search/services/chunking.py`.

Boshlang'ich parametrlar (`.env` orqali o'zgartiriladi):

| Parametr | Qiymat | Ma'nosi |
|---|---|---|
| `CHUNK_MAX_TOKENS` | 256 | Parchaning eng katta uzunligi (model tokenlarida) |
| `CHUNK_OVERLAP_TOKENS` | 50 | Keyingi parcha boshida takrorlanadigan qism |
| `CHUNK_MIN_TOKENS` | 25 | Bundan qisqa "dum" oldingi parchaga qo'shiladi |

Algoritm (har bir sahifa uchun alohida):

1. Matn xatboshilarga (`\n\n`), xatboshilar esa gaplarga bo'linadi. Gap oxiri: `.`, `!`, `?`, `…` dan keyin probel va katta harf/raqam/qo'shtirnoq. `2024 y.`, `va h.k.`, `5 mln.` kabi qisqartmalardan keyin va 3 so'zdan qisqa bo'laklardan keyin gap bo'linmaydi.
2. Har bir gapning uzunligi **modelning o'z tokenizatori** bilan sanaladi (`tokenizer(text, add_special_tokens=False)`).
3. Gaplar ketma-ket parchaga qo'shiladi. Keyingi gap 256 tokendan oshirib yuborsa, joriy parcha yopiladi.
4. Yangi parcha oldingi parchaning oxirgi gaplari bilan boshlanadi (jami ≤ 50 token) — bu **overlap**. Overlap gaplar bo'yicha olinadi, gap o'rtasidan kesilmaydi.
5. 256 tokendan uzun yagona "gap" (masalan, jadval satrlari) so'zlar bo'yicha bo'laklarga ajratiladi.
6. Sahifaning oxirgi parchasidagi yangi qism 25 tokendan kam bo'lsa, u alohida vektor bo'lmaydi va oldingi parchaga qo'shiladi (umumiy chegara 480 token).
7. Parcha hech qachon ikki sahifani birlashtirmaydi, shuning uchun har bir parchaning aniq `page_number` qiymati bor.

**Nega 256/50?** multilingual-e5 kirishni 512 tokenda kesadi, shuning uchun parcha bundan qisqa bo'lishi shart. Aniq qiymat real hujjatlarda tajriba bilan tanlangan: 7 ta PDF (713 sahifa) uch xil sozlama bilan qayta indekslandi va qo'lda belgilangan mos sahifalar bo'yicha baholandi (`evaluate_search --gold`):

| Parcha / overlap (token) | Parchalar soni | MRR | Top-10 dagi mos natijalar (7 so'rov, jami) |
|---|---|---|---|
| 380 / 60 | 1450 | 0.468 | 8 |
| **256 / 50** | 2032 | **0.542** | 10 |
| 200 / 40 | 2569 | 0.301 | 14 |

Uzun parcha (380) bir nechta mavzuni aralashtirib, vektorni "xiralashtiradi". Juda qisqa parcha (200) ko'proq mos parcha topadi, lekin kontekst yetishmagani uchun ularni pastroq o'ringa qo'yadi. 256 token o'zbekcha matnda taxminan bitta xatboshiga teng. 50 token ~1–2 gap. Baholash to'plami kichik (7 ta so'rov), shuning uchun bu natija shu hujjatlar uchun to'g'ri; boshqa turdagi hujjatlar uchun tajribani takrorlash tavsiya etiladi ([TESTING.md](TESTING.md)).

## 4. E5 prefikslari va embedding

Modul: `apps/search/services/embedding.py`.

E5 modellari ikki xil matn turini farqlash bilan o'qitilgan, shuning uchun prefikslar majburiy:

```
parcha:  "passage: Xodimning oylik mehnat haqi ishlagan vaqti va ... aniqlanadi."
so'rov:  "query: ish haqi qanday hisoblanadi"
```

Prefikssiz yoki noto'g'ri prefiks bilan model sifati sezilarli pasayadi. Bu `test_embedding.py` va `test_indexing.py` testlarida tekshiriladi.

- Parchalar 16 tadan **batch** bilan kodlanadi (`EMBEDDING_BATCH_SIZE`); har batchdan keyin interfeysdagi indekslash foizi yangilanadi.
- `normalize_embeddings=True`: har bir vektor uzunligi 1 ga keltiriladi (‖v‖ = 1).
- Natija: 384 o'lchamli `float32` vektor.
- Model har bir jarayonda bir marta yuklanadi. So'rov vektorlari LRU keshda (256 ta) saqlanadi.

## 5. Vektorlarni saqlash

Modul: `apps/documents/models.py`, `apps/documents/services/indexing.py`.

Har bir parcha `documents_documentchunk` jadvaliga yoziladi: `document_id`, `page_number`, `chunk_index`, asl `text`, `token_count` va `embedding vector(384)`. Barcha parchalar bitta tranzaksiyada `bulk_create` bilan yoziladi va hujjat holati shu tranzaksiyaning o'zida `ready` bo'ladi.

## 6. Qidiruv

Modul: `apps/search/services/semantic_search.py`.

1. **Tekshirish.** So'rov 2–500 belgi bo'lishi va kamida bitta harf yoki raqamga ega bo'lishi kerak. Probellar va apostroflar normallashtiriladi.
2. **So'rov embedding'i.** `"query: " + so'rov` → normallangan vektor **q**.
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

   `WHERE d.status = 'ready'` sababli indekslanayotgan yoki qayta indekslash navbatidagi hujjatlar qidiruvga aralashmaydi.
4. **Takrorlarni birlashtirish.** Nomzodlar tartibi saqlangan holda ko'rib chiqiladi. Bitta `(hujjat, sahifa)` juftligidan faqat birinchi (eng yaqin) parcha olinadi. Matni aynan bir xil parchalar (masalan, ikki hujjatdagi bir xil bo'lim) ham bir marta ko'rsatiladi. Bu qadam hech qachon natijani yuqoriroq o'ringa ko'tarmaydi, faqat takrorni olib tashlaydi.
5. **Top 10.** Birinchi 10 ta natija olinadi (`SEARCH_RESULT_LIMIT`), o'xshashlik kamayish tartibida.
6. **Eng mos gapni belgilash.** Har bir natija gaplarga bo'linadi, gaplar shu modelda (`passage:` prefiksi bilan) kodlanadi va so'rov vektoriga eng yaqin gap `<mark>` bilan belgilanadi. Bu kalit so'z qidiruvi emas: belgilangan gapda so'rovdagi so'zlar bo'lmasligi mumkin. Bu qadam xato bersa, natijalar belgilashsiz qaytariladi.

## 7. Kosinus o'xshashligi va foiz

### Formula

Ikki vektor **A** va **B** uchun:

$$
\cos(\mathbf{A}, \mathbf{B}) = \frac{\mathbf{A} \cdot \mathbf{B}}{\lVert \mathbf{A} \rVert \, \lVert \mathbf{B} \rVert}
= \frac{\sum_{i=1}^{n} A_i B_i}{\sqrt{\sum_{i=1}^{n} A_i^2}\,\sqrt{\sum_{i=1}^{n} B_i^2}}
$$

Vektorlar normallangan (‖A‖ = ‖B‖ = 1) bo'lgani uchun bu oddiy skalyar ko'paytmaga teng: cos(A, B) = A · B.

pgvector'ning `<=>` operatori **kosinus masofasini** qaytaradi:

$$
d(\mathbf{A}, \mathbf{B}) = 1 - \cos(\mathbf{A}, \mathbf{B})
$$

Ilovada:

$$
\text{o'xshashlik} = 1 - d, \qquad \text{o'xshashlik foizi} = \text{o'xshashlik} \times 100
$$

Foiz bir xonagacha yaxlitlanadi. **Hech qanday qo'shimcha masshtablash, "kuchaytirish" yoki sun'iy ishonch foizi qo'llanmaydi.** Ekranda ko'rsatilgan son — bazadagi kosinus o'xshashligining aynan o'zi (`test_similarity_is_plain_cosine_similarity` testi buni NumPy bilan alohida hisoblab tekshiradi).

### Sodda sonli misol

Tasavvur qilaylik, vektorlar 3 o'lchamli (haqiqatda 384):

- so'rov: **q** = (0.6, 0.8, 0.0) → ‖q‖ = √(0.36 + 0.64) = 1
- 1-parcha: **p₁** = (0.8, 0.6, 0.0) → ‖p₁‖ = 1
- 2-parcha: **p₂** = (0.0, 0.6, 0.8) → ‖p₂‖ = 1

Hisob:

- cos(q, p₁) = 0.6·0.8 + 0.8·0.6 + 0·0 = 0.48 + 0.48 = **0.96** → masofa 0.04 → **96.0%**
- cos(q, p₂) = 0.6·0 + 0.8·0.6 + 0·0.8 = **0.48** → masofa 0.52 → **48.0%**

Natijalar tartibi: 1-parcha (96.0%), keyin 2-parcha (48.0%).

### Foizni qanday tushunish kerak

- O'xshashlik foizi **ehtimollik emas** va "javob 85% to'g'ri" degan ma'noni bermaydi. U faqat so'rov va parcha vektorlarining modeldagi yo'nalishlari qanchalik yaqinligini ko'rsatadi.
- E5 modellarida ballar tor oraliqda to'planadi. Sinovdagi 10 ta so'rovda 1-o'rindagi natija 84.5–89.3%, 10-o'rindagi 83.1–86.6%, 100-o'rindagi esa taxminan 81–83% oldi. Ya'ni mos va mos bo'lmagan parcha orasidagi farq bir necha foiz punkti. Shuning uchun **mutlaq qiymatdan ko'ra natijalar orasidagi farq va tartib muhimroq**. Haqiqiy so'rovlardagi qiymatlar README'dagi natijalar bo'limida keltirilgan.
- Shu sababli qat'iy chegara (masalan, "80% dan pastini ko'rsatma") qo'yilmagan: bu chegara so'rov uzunligi va mavzuga qarab o'zgaradi va foydali natijalarni yashirib qo'yishi mumkin. Har doim eng yaqin 10 ta natija tartib bilan ko'rsatiladi.
- Foizni boshqa ko'rinishga keltirish (masalan, min-max masshtablash) natijalarni chiroyliroq ko'rsatardi, lekin u har bir so'rovda boshqacha ma'noga ega bo'lib qolardi va soxta aniqlik taassurotini berardi. Shuning uchun xom kosinus qiymati tanlangan.
