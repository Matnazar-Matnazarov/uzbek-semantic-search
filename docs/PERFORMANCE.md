# Tezlik va resurslar: nima ölçandi va nima özgartirildi

Bu hujjatda qidiruv nima uçun sekin bölgani, qanday tezlaştirilgani va har bir özgarişning narxi ölçovlar bilan körsatilgan. Barça raqamlar bitta kompyuterda olingan: Intel Core i5-10210U (4 yadro / 8 oqim, noutbuk protsessori), GPU yöq; 7 ta PDF, 713 sahifa, 2032 parça.

## 1. Natija

| Körsatkiç | Oldin (PyTorch) | Hozir (ONNX Runtime) |
|---|---|---|
| Interfeysdagi qidiruv javobi | 1.3–2.6 s | ~20–50 ms |
| Serverdagi qidiruv (sörov embedding + pgvector + belgilaş) | 1.3–2.5 s | ~20–30 ms |
| `web` konteyneri xotirasi | ~1.1 GB | ~0.6 GB |
| `worker` xotirasi (indekslaş paytida, eng yuqori) | ~1.1 GB | ~1.05 GB |
| `worker` xotirasi (navbat böş) | — | ~0.64 GB |
| Ilova Docker image'i | 2.34 GB | 0.69 GB |
| Model yuklanişi | ~2.3 s | ~1.0 s |
| 713 sahifani indekslaş | 2.7–3.5 daqiqa (faqat parçalar) | 7–8 daqiqa (parçalar + gaplar; ikki ölçov: 415 s va 480 s) |
| Qidiruv sifati (MRR, 7 ta sörov) | 0.542 | 0.542 (natijalar bir xil) |

## 2. Qidiruv nima uçun sekin edi

Profil qilinganda vaqtning deyarli hammasi **eng mos gapni belgilaş** qadamiga ketayotgani aniqlandi. Har bir qidiruvda topilgan 10 ta parça gaplarga bölinar va har bir gap (jami ~70–80 ta) model orqali ötkazilardi. pgvector qidiruvining özi esa ~25 ms edi.

**Yeçim: gap vektorlarini indekslaş vaqtida hisoblaş.** Indekslaşda har bir parçaning gaplari ham vektorga aylantiriladi va parça qatorida saqlanadi (`DocumentChunk.sentence_embeddings`, `float16` baytlar). Qidiruvda 10 ta natijaning gap vektorlari bitta SQL sörov bilan olinadi va sörov vektori bilan köpaytiriladi. Endi qidiruvda model faqat **bir marta** çaqiriladi — sörovning özi uçun.

Narxi:
- indekslaş uzoqroq: parçalardan taşqari 9 868 ta takrorlanmas gap ham vektorga aylantiriladi. Ustma-ust parçalarda bir xil gap ikki marta uçraydi, şuning uçun gaplar hujjat böyiça takrorlanmas qilib olinadi va har biri bir marta hisoblanadi;
- baza kattalaşadi: `float16` da bitta gap 768 bayt, jami ~8 MB (10 968 ta gap vektori; butun baza 28 MB).

Indekslaş hujjat uçun bir marta, qidiruv esa har kuni köp marta bajariladi, şuning uçun bu töğri almaşuv.

## 3. PyTorch örniga ONNX Runtime

Inference uçun PyTorch va `sentence-transformers` şart emas: model egalari Hugging Face'da ONNX nusxasini çiqargan. ONNX Runtime faqat inference uçun möljallangan, örnatiş hajmi kiçik va CPU uçun optimallaştirilgan.

Tekşiruv: ONNX bilan hisoblangan vektorlar bazadagi PyTorch vektorlari bilan soliştirildi — 100 ta parçada kosinus 1.0000. Töliq qayta indekslaşdan keyin baholaşdagi barça örinlar va MRR (0.542) özgarmadi.

Kod: `apps/search/services/embedding.py` — `OnnxEncoder` tokenlaydi, ONNX Runtime'da transformer'ni işga tuşiradi, padding'siz örtaça oladi (mean pooling) va L2 böyiça normallaydi; bu `sentence-transformers` qiladigan işning aynan özi.

## 4. Tokenizator: SentencePiece

Jarayon xotirasini qismlarga ajratib ölçaganda kutilmagan natija çiqdi: Hugging Face `tokenizers` kutubxonasi `tokenizer.json` ni yuklaganda **~280 MB** RAM olar ekan (250 ming tokenli luğat). Modelning asl `sentencepiece.bpe.model` fayli bilan SentencePiece kutubxonasi ~55 MB oladi.

| Qism | RAM |
|---|---|
| Python + Django | ~60 MB |
| `tokenizers` + `tokenizer.json` | ~280 MB |
| SentencePiece + `sentencepiece.bpe.model` | ~55 MB |
| ONNX model (`float32`) | ~460 MB |

Token id'lari soliştirildi: 2038 ta parçadan 2036 tasida aynan bir xil, qolgan ikkitasida bitta söz boşqaça bölingan. Vektorlar kosinusi 1.00000 (400 ta parça). XLM-RoBERTa luğatidagi siljiş (`<s>`=0, `<pad>`=1, `</s>`=2, `<unk>`=3, SentencePiece id'lari +1) `XlmrTokenizer` sinfida va testda.

## 5. ONNX Runtime sozlamalari

| Sozlama | Qiymat | Sabab |
|---|---|---|
| `graph_optimization_level` | `ORT_ENABLE_ALL` | Grafni birlaştiriş (fusion) — tezroq |
| `inter_op_num_threads` | 1 | Transformer ketma-ket graf; parallellik operator içida (`intra_op`) |
| `intra_op_num_threads` | `EMBEDDING_THREADS` (0 = barça yadrolar) | Bir serverda boşqa servislar bölsa çeklaş mumkin |
| `enable_cpu_mem_arena` | `False` | Arena katta batch uçun olingan xotirani jarayon oxirigaça uşlab turadi. Ölçov: öçirilganda tezlik bir xil, indekslaşdan keyin worker ~140 MB kam xotira uşlaydi |
| `ORT_DISABLE_TELEMETRY` | `1` | ONNX Runtime 1.32 telemetriyasi öçirilgan (ilova taşqariga murojaat qilmasligi kerak) |

**Hujjatdan keyin xotirani qaytariş.** PDF'dan matn ajratiş va katta hujjatni vektorlaş yuzlab MB vaqtinçalik xotira oladi. glibc böşatilgan xotirani öz "heap"larida saqlab qoladi, şuning uçun böş turgan worker eng katta hujjatdagi çöqqi xotirani uşlab turardi. Har bir hujjatdan keyin `gc.collect()` va `malloc_trim(0)` çaqiriladi (`apps/documents/tasks.py :: release_memory`). Ölçov: Docker'da 7 ta hujjat indekslangandan keyin böş turgan worker ~0.98 GB örniga ~0.64 GB uşlaydi; lokal sinovda (4 ta hujjat ketma-ket) ~690 MB örniga ~600 MB. `MALLOC_ARENA_MAX=2` ham sinab körildi: xotira kamaymadi (~730 MB) va indekslaş sekinlaşdi, şuning uçun işlatilmadi.

Indekslaşda parçalar uzunligi böyiça saralanib (eng uzunidan) batch'larga bölinadi: bir batch içidagi matnlar uzunligi yaqin, padding uçun behuda hisob kam. Natija kiriş tartibida qaytariladi. Batch hajmi ham ölçandi: 16, 32 va 64 dan eng tezi 16 (2396 ta gap: 34 s, 48 s, 51 s), şuning uçun standart 16 qoldirildi.

## 6. int8 model nima uçun standart emas

Model repozitoriysida int8 kvantlangan nusxa ham bor (`onnx/model_qint8_avx512_vnni.onnx`, 118 MB). U ölçandi:

| | `model.onnx` (float32) | `model_qint8_avx512_vnni.onnx` (int8) |
|---|---|---|
| Jarayon xotirasi (model yuklangaç) | ~615 MB | ~280 MB |
| 713 sahifani indekslaş (parçalar + gaplar) | 406 s | 277 s |
| MRR (7 ta sörov) | **0.542** | 0.416 |
| «pul ötkazmalari» sörovida birinçi mos natija | 1-örin | 11-örin |

int8 resursni sezilarli tejaydi, lekin qidiruv sifati pasayadi. Qidiruv ilovasi uçun sifat muhimroq, şuning uçun standart — `float32`. Xotira juda tanqis serverda: `.env` da `EMBEDDING_ONNX_FILE=onnx/model_qint8_avx512_vnni.onnx` (hujjatlar avtomatik qayta indekslanadi).

Indekslaş vaqtlari lokal muhitda olingan (ONNX Runtime arenasi yoqilgan holatda); Docker'dagi ölçov 1-bölimda.

## 7. Model almaşganda qayta indekslaş

Har bir hujjatda vektorlar qaysi model bilan hisoblangani saqlanadi: `embedding_model = "intfloat/multilingual-e5-small@614241f622f5:onnx/model.onnx"` (model nomi, commit va ONNX fayl). `worker` işga tuşganda boşqa qiymatli hujjatlarni avtomatik navbatga qöyadi. Şu tufayli PyTorch'dan ONNX'ga ötiş yoki `float32` ↔ `int8` almaştiriş qölda heç narsa qilmasdan işlaydi va bazada turli modellarning vektorlari aralaşib qolmaydi.

## 8. Qanday ölçandi

- **Qidiruv vaqti:** Docker'dagi ilovaga `curl` bilan 10 ta turli sörov (HTMX fragmenti) yuborildi. Server vaqti — `semantic_search` logidagi `took=` qiymati (sörovni tekşiriş, embedding, pgvector, takrorlarni olib taşlaş va belgilaş): yangi sörovlarda 17–27 ms, keşdagi takroriy sörovda 13–14 ms. HTTP javobning töliq vaqti 18–46 ms.
- **Xotira:** `docker stats` (konteyner xotirasi), lokal ölçovlarda `/proc/self/status` dagi `VmRSS` va `ru_maxrss`.
- **Indekslaş:** barça hujjatlar `pending` holatiga qaytarilib, worker ularni boşidan oxirigaça indekslagan vaqt.
- **Sifat:** `make evaluate` (`docs/evaluation/gold.json` böyiça MRR).

## 9. Yana nima qiliş mumkin

- GPU yoki OpenVINO: indekslaş bir neça barobar tezlaşadi.
- `halfvec(384)`: asosiy vektorlar uçun ham ikki barobar kam joy (pgvector 0.7+); sifatga ta'sirini ölçaş kerak.
- Web va worker uçun bitta embedding servisi (masalan, alohida HTTP servis): model xotirada bir marta turadi. Hozirgi hajmda bu murakkablikka arzimaydi.
