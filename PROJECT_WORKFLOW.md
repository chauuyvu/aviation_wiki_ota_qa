# QUY TRÌNH LÀM VIỆC, TIẾN ĐỘ HIỆN TẠI & KẾ HOẠCH HOÀN THÀNH BÁO CÁO

**Đề tài tổng thể:** *An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems*  
**Thành viên thực hiện:** Vũ Châu Uy (`chauuyvu`) & Lưu Gia Huy (`huy1108-h`)  
**Repository:** https://github.com/chauuyvu/aviation_wiki_ota_qa  
**Cập nhật lần cuối:** 2026-12-17

> **Mục đích file này:** Giúp cả 2 thành viên nhìn vào là biết ngay **dự án đang dừng ở bước nào**, **phần nào đã xong**, **phần nào chưa làm**, **quy chuẩn thu thập dữ liệu thật**, và **lộ trình các việc cần làm tiếp theo để hoàn thiện báo cáo & 3 bài báo**.  
> **Bản giao diện tương tác (mở trực tiếp trên trình duyệt để tick checkbox, chỉnh sửa mục chưa làm & kiến thức hướng dẫn):** Mở file [**`PROJECT_WORKFLOW.html`**](PROJECT_WORKFLOW.html) sau khi `git pull`.

---

## 1. CHECKPOINT HIỆN TẠI (ĐANG ĐỨNG Ở ĐÂU?)

```text
[XONG] Bước 1: Đặc tả kiến trúc C1-C4, Schema Pydantic, Khung bài báo IEEE & Đẩy GitHub
   │
[XONG] Bước 2A-Prototype: Lõi code Semantic Tree (C1) + Wiki Store & KG (C2) + Validator (bản thử 156 trang mẫu)
   │
[XONG] Bước 2A-Real: HUY ĐÃ THU THẬP FULL DỮ LIỆU THẬT (146 trang crawl, 332 policy records, 10 CAAV, 100 FAQ, 376 chunks PostgreSQL)
   │
[XONG] Giai đoạn A: Đo Volume Crawl (166.970 từ, 376 chunks) + Nạp 342 trang Wiki KB thật (442 nút Tree, 727 cạnh KG, 0 lỗi) + Đánh giá trên 100 FAQ thật
   │
[XONG] Giai đoạn B: Xây dựng Semantic-Aware Hybrid RAG (C3: E5-small + BM25Okapi + Hybrid NLU + 1-Hop KG + Grounded LLM) & kiểm thử 6 hệ thống
   │
[XONG] Giai đoạn C: Xây Benchmark 4 Tier + Chạy thực nghiệm 7 hệ thống & RAGAS / Kiểm định thống kê (C4)
   │
   ▼  ◄◄◄ HIỆN TẠI ĐANG DỪNG TẠI ĐÂY (BƯỚC TIẾP THEO)
[ĐANG TỚI] Giai đoạn D: Đổ số liệu thật + Biểu đồ vào bài báo IEEE (paper/main.tex) & Hoàn thiện báo cáo
   │
[CHƯA LÀM] Giai đoạn E: Mở rộng OTA AI Agent (Paper 3) & Demo giao diện Streamlit
```

---

## 2. NHỮNG GÌ ĐÃ HOÀN THÀNH (ĐÃ CÓ TRONG REPO)

- [x] **Bước 1 — Chốt kiến trúc tổng thể & lộ trình 3 Paper:**
  - Tài liệu đặc tả đầy đủ C1–C4, công thức LaTeX chuẩn và phân ranh giới 3 bài báo: `docs/01_SYSTEM_SPECIFICATION.md`.
  - Schema chuẩn hóa bằng Pydantic v2 (hỗ trợ cả `vietjet_air`, `sun_phuquoc_airways`, `caav_general`): `src/schema.py`.
- [x] **Bước 2A (Lõi thuật toán Paper 1 — bản chạy thử với dữ liệu mẫu):**
  - Cây ngữ nghĩa 5 tầng + cắt tỉa nhánh Eq. (1) + Hierarchical Relaxation: `src/semantic_tree.py`.
  - Kho trang Wiki + Đồ thị tri thức nhẹ NetworkX + Bộ kiểm định nhất quán (0 broken link, 0 temporal overlap): `src/wiki_store.py`.
  - Script đánh giá cấu trúc KB, độ phủ KG, chi phí bảo trì OTA & truy vấn cấu trúc: `experiments/run_paper1_kb_eval.py` (kết quả mẫu nằm trong `results/paper1/`).
- [x] **Khung bài báo IEEE LaTeX chuẩn (chưa điền số đo thật):**
  - File `paper/main.tex` (đã cập nhật đúng tên đề tài mới, sửa sạch lỗi font công thức Eq. 1–3, thêm sơ đồ TikZ Figure 1, gỡ toàn bộ số liệu giả định, để `--` ở Table I & II chờ số liệu thật) và bản xem trước `paper/manuscript_preview.md`.
- [x] **Thiết lập GitHub chung cho nhóm:**
  - Repo `chauuyvu/aviation_wiki_ota_qa`, `.gitignore`, `README.md`, `requirements.txt`, cấu trúc thư mục chờ dữ liệu thô `data/raw/{policies,faq,crawled}/`.

> **Lưu ý quan trọng về dữ liệu hiện có trong repo:**  
> File `data/wiki_pages/aviation_wiki_kb.json` hiện tại mới là **dữ liệu mẫu 156 trang của 4 hãng** (*Vietnam Airlines, Vietjet Air, Bamboo Airways, Vietravel Airlines*) để kiểm thử code C1–C2. **Chưa có dữ liệu thật của `Sun PhuQuoc Airways` và chưa đạt đúng quy mô `300 policy records + 100 FAQ + crawled data` theo yêu cầu báo cáo.**

---

## 3. GIAI ĐOẠN 2A (DỮ LIỆU THẬT) — ĐÃ HOÀN THÀNH (ĐÃ MERGE TỪ `huy/data-2a`)

### 3.1. Checklist thu thập dữ liệu bắt buộc — **Lưu Gia Huy (`@huy1108-h`) phụ trách FULL** (tick `[x]` khi hoàn thành)

- [x] **[Huy] Crawled Airline Info — Vietjet Air (`vietjetair.com`):** Lưu toàn bộ trang chính sách chính thức vào `data/raw/crawled/vietjet/` + ghi nguồn & ngày tải vào `data/raw/crawled/sources.csv`. *(Xong 2026-12-15: 48 tài liệu, gồm 17 nhóm FAQ — xem `data/raw/crawled/crawled_airline_info.xlsx`)*
- [x] **[Huy] Crawled Airline Info — Sun PhuQuoc Airways (`sunphuquocairways.com`):** Lưu toàn bộ trang chính sách chính thức vào `data/raw/crawled/sun_phuquoc/` + ghi nguồn & ngày tải vào `data/raw/crawled/sources.csv`. *(Xong 2026-12-15: 98 tài liệu — script `scripts/crawl_airline_pages.py`)*
- [x] **[Huy] ~150 Airline Policy Records — Vietjet Air:** Điền vào `data/raw/policies/policies_vietjet.csv` theo mẫu `policies_template.csv` (4 hạng vé × 2 nhóm tuyến `<7h` & `>=7h` × đầy đủ nghiệp vụ & Infobox số liệu). *(Xong 2026-12-15: 147 records — script `scripts/build_policy_records.py`, xem `data/raw/policies/policies_records.xlsx`)*
- [x] **[Huy] ~150 Airline Policy Records — Sun PhuQuoc Airways:** Điền vào `data/raw/policies/policies_sunphuquoc.csv` theo mẫu `policies_template.csv` (5 hạng vé × nhóm tuyến × đầy đủ nghiệp vụ & phụ phí) để gộp đủ **300 policy records**. *(Xong 2026-12-15: 185 records; tổng 2 hãng 332 — mọi con số đã được kiểm tra khớp trang nguồn)*
- [x] **[Huy] 50 câu FAQ thật — Vietjet Air:** Điền vào `data/raw/faq/faq_vietjet.csv` theo mẫu `faq_template.csv`, giữ nguyên cách hỏi thật & `source_url`. *(Xong 2026-12-16: 50 câu trích nguyên văn từ trang /vi/faq — script `scripts/build_faq.py`)*
- [x] **[Huy] 50 câu FAQ thật — Sun PhuQuoc Airways:** Điền vào `data/raw/faq/faq_sunphuquoc.csv` theo mẫu `faq_template.csv` để gộp đủ **100 FAQ**. *(Xong 2026-12-16: 50 câu nguyên văn từ trang FAQ + mục FAQ (JSON-LD) của các trang dịch vụ; không tự đặt câu nào)*
- [x] **[Huy] 8–10 quy định chung CAAV (nút KG dùng chung):** Chuẩn hóa vào `data/raw/policies/caav_general.csv` (chất lỏng 100ml, pin lithium, CCCD/VNeID, cửa khởi hành 15p, chậm chuyến >5h). *(Xong 2026-12-16: 10 records — chất lỏng quốc tế, pin lithium, vật phẩm nguy hiểm, giấy tờ nội địa (TT 14/2026/TT-BCA) & quốc tế, dịch vụ khi chậm, bồi thường ứng trước, miễn bồi thường, từ chối vận chuyển, đổi số hiệu = hủy chuyến (TT 48/2026/TT-BXD). Bỏ "cửa khởi hành 15p" vì 2 hãng quy định khác nhau, không phải quy định chung)*

| Nguồn dữ liệu | Chỉ tiêu bắt buộc | Hãng bay mục tiêu | Thư mục lưu trong repo | Trạng thái |
|---|---|---|---|---|
| **Crawled airline information** | Thu thập đầy đủ các trang chính sách chính thức; **đo volume tự động** (số trang, số từ/token, số chunk) | Vietjet Air & Sun PhuQuoc Airways | `data/raw/crawled/vietjet/`<br>`data/raw/crawled/sun_phuquoc/` | `[x] Đã crawl 146 tài liệu (đo volume chờ A1)` |
| **Airline policy records** | **300 bản ghi chính sách chuẩn hóa** (~150 Vietjet Air + ~150 Sun PhuQuoc Airways) | Vietjet Air & Sun PhuQuoc Airways | `data/raw/policies/policies_300.csv` | `[x] Đã có 332 records (147 VJ + 185 SPA), chờ A2 gộp thành policies_300.csv` |
| **FAQ** | **100 câu hỏi–đáp thực tế** (~50 Vietjet Air + ~50 Sun PhuQuoc Airways) | Vietjet Air & Sun PhuQuoc Airways | `data/raw/faq/faq_100.csv` | `[x] Đã có 100 FAQ thật (50 VJ + 50 SPA), chờ A2 gộp thành faq_100.csv` |
| **CAAV General Rules** *(bổ sung KG)* | ~8–10 quy định chung của Cục Hàng không VN (chất lỏng, pin lithium, CCCD/VNeID, cửa khởi hành, chậm/hủy chuyến) | Áp dụng chung | `data/raw/policies/caav_general.csv` | `[x] Đã có 10 quy định chung (related_topics trỏ tới record 2 hãng)` |

### 3.2. Nguồn website chính thức cần thu thập

1. **Vietjet Air** — `https://www.vietjetair.com`
   - *Điều kiện giá vé (Fare Rules)* cho 4 hạng: **Eco, Deluxe, SkyBoss, SkyBoss Business** (tách rõ nhóm chặng nội địa/quốc tế `<7h` và quốc tế `>=7h`).
   - *Hành lý xách tay & hành lý ký gửi* (hạn mức kg, kích thước `56x36x23cm`, `119x119x81cm`, giới hạn `32kg/kiện`).
   - *Biểu phí & lệ phí* (đổi ngày/giờ/chặng, đổi tên, mua thêm hành lý, phí sân bay, bảo lưu `Credit Shell`, `No-show`).
   - *Làm thủ tục (Check-in online / tại sân bay)*, *Điều lệ vận chuyển*, *Hành lý đặc biệt / trẻ em / phụ nữ mang thai*.
   - *Trang Câu hỏi thường gặp (FAQ)*.
2. **Sun PhuQuoc Airways** — `https://www.sunphuquocairways.com`
   - *Điều kiện giá vé (Fare Rules)* theo đúng hệ hạng vé của hãng: **Economy Lite, Economy Classic, Economy Flex, Economy Plus, Business**.
   - *Hành lý xách tay* (`7kg` Economy/Premium Economy, `14kg` Business, kích thước `56x36x23cm`) và *Hành lý ký gửi* (`1x23kg`, `2x23kg`, kích thước `158cm`, quy định trẻ sơ sinh theo tuyến).
   - *Phí hành lý quá cước / quá cân (`23–32kg`) / quá khổ (`158–203cm`)*.
   - *Quy định hoàn vé, đổi vé, sửa tên, Check-in, hành lý đặc biệt (golf, xe đẩy, thú cưng)*.
   - *Trang Câu hỏi thường gặp (FAQ) / Hỗ trợ khách hàng*.

### 3.3. Quy chuẩn file đầu vào (để 2 người làm không bị lệch định dạng)

#### A. File `data/raw/crawled/` + bảng nhật ký `data/raw/crawled/sources.csv`
- Lưu nguyên trang web chính thức (HTML, Markdown, TXT hoặc PDF điều lệ vận chuyển) vào đúng thư mục hãng (`vietjet/` hoặc `sun_phuquoc/`).
- Ghi đầy đủ vào `sources.csv` các cột:
  `doc_id, airline, category, title, source_url, local_file, captured_date, language`

#### B. File `data/raw/policies/policies_300.csv` (300 dòng, UTF-8)
Mỗi dòng là **1 điều khoản chính sách nguyên tử** (atomic policy record):
```text
record_id, airline, service, fare_class, route_scope, valid_from, valid_to, status,
title, summary, body,
weight_limit_kg, dimensions_cm, fee_vnd, refundable, changeable, deadline_min,
related_topics, source_url, captured_date
```
*Gợi ý phân bổ 300 records:*
- **Vietjet Air (~150 records):** 4 hạng vé × 2 nhóm tuyến × các nghiệp vụ (xách tay, ký gửi, đổi ngày/giờ, đổi hành trình, đổi tên, hoàn/Credit Shell, check-in, no-show, phòng chờ/ưu tiên, hành lý đặc biệt/quá cước, phiên bản quy định cũ nếu có).
- **Sun PhuQuoc Airways (~150 records):** 5 hạng vé × nhóm tuyến (Nội địa / Đông Nam Á / Quốc tế) × các nghiệp vụ tương tự + quy định hành lý trẻ sơ sinh, quá cân/quá khổ, đổi tên, hoàn/đổi vé.

#### C. File `data/raw/faq/faq_100.csv` (100 dòng, UTF-8)
```text
faq_id, airline, category, fare_class_hint, question, official_answer,
related_record_ids, tier_hint, source_url, captured_date
```
*Nguyên tắc chống thiên vị (Anti-Data-Leakage):*
- Giữ nguyên câu hỏi thực tế từ trang FAQ hoặc khách hàng OTA (không tự chế câu hỏi theo đúng từ điển đồng nghĩa của code).
- Chia đều ~50 câu Vietjet Air + ~50 câu Sun PhuQuoc Airways, bao phủ đủ các nhóm: hành lý, hoàn/đổi vé, check-in, giấy tờ, phụ phí/ngoại lệ.

### 3.4. Phân công chính thức cho giai đoạn thu thập dữ liệu & dựng pipeline

| Thành viên | Phần phụ trách chính thức | Sản phẩm đầu ra cần push lên repo |
|---|---|---|
| **Lưu Gia Huy (`@huy1108-h`)** | **Thu thập FULL dữ liệu thật** cho cả **Vietjet Air** & **Sun PhuQuoc Airways** (+ quy định chung CAAV) theo các file template có sẵn | `data/raw/crawled/{vietjet,sun_phuquoc}/*`, `data/raw/crawled/sources.csv`, `data/raw/policies/{policies_vietjet,policies_sunphuquoc,caav_general}.csv` (300+ records), `data/raw/faq/{faq_vietjet,faq_sunphuquoc}.csv` (100 FAQ) |
| **Vũ Châu Uy (`@chauuyvu`)** | Thiết kế kiến trúc, viết Ingestion Pipeline + Volume Profiler + lõi Semantic-Aware Hybrid RAG (C3) & chạy thực nghiệm C4 ngay khi Huy đổ dữ liệu xong | `src/ingest/*`, `src/embeddings.py`, `src/nlu.py`, `src/kg_expander.py`, `src/retriever.py`, `experiments/*` |

---

## 4. TỔNG HỢP CÁC PHẦN CHƯA LÀM & LỘ TRÌNH HOÀN THIỆN BÁO CÁO

### Giai đoạn A — Chuẩn hóa & Nạp Dữ liệu Thật *(ĐÃ HOÀN THÀNH 2026-12-17)*
- [x] **A1.** Viết `src/ingest/volume_profiler.py`: đã đo chính xác volume 146 trang crawl (`8.41 MB` raw, `970.9 KB` text, `166.970` từ, `376` chunks `600w/100ov`, `437` chunks `512w/64ov`) — xuất `results/paper1/crawl_volume_profile.json` & `crawl_volume_by_airline.csv`.
- [x] **A2.** Viết `src/ingest/build_real_wiki_kb.py` + `src/taxonomy.py`: chuyển hóa 332 policy records + 10 CAAV thành **342 trang Wiki thật** (`data/wiki_pages/aviation_wiki_kb_real.json`), đồng thời gộp `policies_332_plus_caav.csv` và `faq_100.csv`.
- [x] **A3.** Cập nhật `src/schema.py` & `src/semantic_tree.py` theo đúng 13 hạng vé thật, 29 `route_scope`, `TemporalWindow` mở & cắt tỉa chính xác theo ngày (`ref_date`).
- [x] **A4.** Chạy lại `experiments/run_paper1_kb_eval.py` trên dữ liệu thật → `passed=true` (`0` lỗi, `442` nút Tree, `727` cạnh KG, giảm `52.1x` công sức sửa CAAV; trên 100 FAQ thật C1+C2 giảm Cross-Airline Err từ `41.0% → 0.0%`).

### Giai đoạn B — Xây dựng Hệ thống Semantic-Aware Hybrid RAG (C3) *(ĐÃ HOÀN THÀNH 2026-12-17)*
- [x] **B1.** Cài đặt `src/embeddings.py`: `intfloat/multilingual-e5-small` (cache đĩa `.cache/`) + `BM25Okapi` (`rank-bm25`) với chuẩn hóa đồng thang điểm Dense + BM25 (Eq. 2).
- [x] **B2.** Cài đặt `src/nlu.py`: **Hybrid NLU** xử lý bẫy so sánh chéo hãng, so sánh song song 2 hãng, suy luận hạng vé đời thường và trích xuất ngày/tháng/năm.
- [x] **B3.** Cài đặt `src/kg_expander.py`: **Bounded 1-Hop Lightweight KG Expansion** (Eq. 3, `m=2`, `tau_kg=0.87`) có khóa phạm vi hãng (chặn rò rỉ hãng đối thủ qua nút CAAV).
- [x] **B4.** Cài đặt `src/retriever.py`: đủ **6 cấu hình retrieval** (`BM25 Flat`, `Dense Flat`, `Hybrid Flat`, `Wiki-Enriched Flat C2`, `Tree + Wiki C1+C2`, `Full Proposed C1+C2+C3`) + kiểm thử `scripts/verify_stage_b.py`.
- [x] **B5.** Cài đặt `src/generator.py` & `src/pipeline.py`: **Grounded LLM Generation** hỗ trợ Gemini API / Ollama / Offline Grounded Fallback có trích dẫn `[page_id]` và cơ chế `abstention`.

### Giai đoạn C — Thực nghiệm Chặt chẽ & Đánh giá C4 (lấy số liệu thật cho báo cáo)
- [x] **C1.** Xây bộ **Benchmark đánh giá độc lập** từ **100 FAQ thật** + bổ sung các câu hỏi kiểm thử nâng cao (câu hỏi nhiều điều kiện, bẫy so sánh chéo Vietjet vs Sun PhuQuoc, bẫy thời gian, câu hỏi multi-hop KG).
  - ✅ `data/benchmark/benchmark_queries.csv` (140 câu, sinh bằng `scripts/build_benchmark.py`): Tier 1 = 78, Tier 2 = 22 (100 FAQ thật, nguyên văn) · Tier 3 = 20, Tier 4 = 20 (câu thử thách tự soạn, đáp án từ policy record thật; ghi `challenge` ở cột `notes`).
  - Lưu ý cho C2: 44 FAQ chưa có policy record trả lời nên `gt_primary_ids` = trang crawl nguồn (`VJ_CRAWL_*`/`SPA_CRAWL_*`, cột `source_doc_id`). Wiki KB không chứa các trang này nên không hệ nào trả lời được: loại khỏi phép đo retrieval chính, dùng để đo abstention ở C3.
- [x] **C2.** Chạy `experiments/run_paper2_retrieval_eval.py`: đo đầy đủ **NLU Metrics** (`Airline/Service/Fare F1`, `Temporal Acc`, `Intent Acc`) và **Retrieval Metrics** (`P@1`, `R@3`, `MRR`, `NDCG@5`, `Cross-Airline Err`, `Temporal Err`, `Multi-Hop Coverage`, `Latency`) + kiểm định thống kê (*Paired Bootstrap / Wilcoxon*, $p < 0.01$).
  - ✅ Kết quả trong `results/paper2/` (`nlu_metrics`, `retrieval_summary`, `retrieval_significance`, `retrieval_per_query`), đo trên 96 câu có đáp án trong KB, ngân sách 5 trang như nhau. Proposed: P@1 = 0.635, R@3 = 0.790, MRR = 0.738, NDCG@5 = 0.778, Temporal Err = 0%, Multi-Hop Coverage = 85%.
  - ⚠️ Proposed chỉ hơn **có ý nghĩa thống kê (p < 0.01) so với BM25 Flat**; so với Dense/Hybrid/Wiki Flat thì chưa. Cross-Airline Err ở Tier 3 là 25% (Dense/Hybrid/Wiki Flat: 10%) do `src/nlu.py` xem cả 5 câu bẫy "hãng A thế này, còn hãng B thì sao?" là câu so sánh 2 hãng. Nếu sửa NLU thì phải soạn câu bẫy mới để đo lại, vì 5 câu này đã bị xem đáp án.
  - ⚠️ Số Hit/MRR trên "100 FAQ" ở A4 và `scripts/verify_stage_b.py` tính cả 44 FAQ không có đáp án trong KB (luôn trượt), nên điểm tối đa chỉ là 0.56.
- [x] **C3.** Chạy `experiments/run_paper2_e2e_rag_eval.py`: đánh giá **End-to-End QA** so sánh `Zero-Shot LLM`, `Dense Flat RAG`, `Hybrid Flat RAG`, và `Proposed` theo **RAGAS** (`Context Precision`, `Context Recall`, `Faithfulness`, `Answer Relevancy`), `Numeric/Key-Fact Accuracy (%)` và `Hallucination Rate (%)`.
  - ✅ 140 câu × 4 hệ, LLM sinh và giám khảo đều là `qwen2.5:7b` (Q4, chạy máy cá nhân qua Ollama), kết quả ở `results/paper2/e2e_*`. Proposed / Hybrid / Dense / Zero-Shot: Key-Fact Accuracy = 65.8 / 54.8 / 53.6 / 19.4% (55 câu có con số) · Context Recall = 0.851 / 0.832 / 0.785 / – · Faithfulness = 0.732 / 0.705 / 0.702 / – · từ chối đúng câu ngoài KB = 70.5 / 54.5 / 59.1 / 0% (44 câu).
  - ⚠️ Proposed hơn **có ý nghĩa (p < 0.01) so với Zero-Shot** về Key-Fact Accuracy, Hallucination và từ chối câu ngoài KB; so với Dense/Hybrid thì chỉ Context Precision đạt p < 0.01 (0.326 so với 0.225/0.237), **các chỉ số về chất lượng câu trả lời đều chưa đạt**. Ở Tier 4, Proposed lấy tài liệu tốt hơn nhưng câu trả lời không đúng hơn (0.65 so với 0.66).
  - ⚠️ Hallucination (Zero-Shot 36.5%, Dense/Hybrid 0%, Proposed 1%) là cận dưới: chỉ bắt con số không có trong tài liệu, không bắt con số gán nhầm hãng/điều kiện. Answer Relevancy chỉ để tham khảo vì giám khảo hay chấm 0 cho câu trả lời thẳng. Context Precision của Proposed cao một phần do lấy ít trang hơn (trung bình 3.7 so với 5).
  - Kiểm giám khảo Faithfulness trên 36 cặp: đáp án đúng 0.81, đáp án bị sửa số 0.09 (`qwen2.5:3b` chỉ 0.34 / 0.05 nên không dùng). 2 lượt chấm Faithfulness bị lỗi, để trống.
- [x] **C4.** Viết `experiments/generate_paper_artifacts.py`: tự động xuất bảng LaTeX và biểu đồ chất lượng cao (300 DPI: so sánh theo Tier, Ablation Study, phân tích độ nhạy $\alpha$ và $\tau_{\text{kg}}$).
  - ✅ `results/paper2/tables/{retrieval,qa}.tex` (cùng nhãn `tab:retrieval_results`, `tab:qa_results` với `paper/main.tex`), `results/paper2/figures/{tier,ablation,sensitivity}.png` (300 DPI), `results/paper2/sensitivity.csv`.
  - ⚠️ $\tau_{\text{kg}} \le 0.86$ cho Multi-Hop Coverage 95% thay vì 85% ở giá trị đang dùng 0.87. Không đổi tham số theo biểu đồ này, vì đó là chỉnh hệ thống trên chính tập kiểm tra; muốn đổi thì cần tập câu hỏi riêng để chọn.

### Giai đoạn D — Hoàn thiện Báo cáo & Bản thảo Bài báo (Paper 1 & Paper 2) *(ĐÃ XONG D1–D3 ngày 2026-12-18)*
- [x] **D1.** Cập nhật 100% số liệu đo thật (volume 146 trang crawl/376 chunks, 342 trang Wiki, 442 nút Tree, 727 cạnh KG, Table I–III, 3 hình 300 DPI) vào `paper/main.tex`, `paper/manuscript_preview.md`, và xuất bản Word hoàn chỉnh `paper/Aviation_Wiki_Semantic_Knowledge_Framework_IEEE_Complete.docx` (`scripts/build_docx_report.py`).
- [x] **D2.** Viết phân tích lỗi định tính & Case Studies thực tế (`BQ_T3_002`, `BQ_T3_013`, `BQ_T4_008`, `BQ_FAQ_VJ_027`, lỗi NLU `BQ_T3_008–012`) + tách riêng bản thảo `paper/paper1_wiki_knowledge_model/main.tex` và `paper/paper2_semantic_aware_rag/main.tex`.
- [x] **D3.** Dọn các file thử nghiệm cũ (`run_aviation_experiment.py`, `experiment_overall_results.csv`, `experiment_tier_results.csv`) vào `archive/`.
- [ ] **D4.** Biên dịch PDF cuối cùng trên Overleaf (`paper/main.tex` + `results/paper2/figures/*.png`) & 2 tác giả rà soát lần cuối trước khi nộp.

### Giai đoạn E — OTA AI Agent & Giao diện Demo Streamlit (Paper 3) *(ĐÃ HOÀN THÀNH 2026-12-19)*
- [x] **E1.** Xây `src/agent/`: `dialogue_state.py` (Multi-Turn Slot Filling), `ota_tools.py` (5 công cụ OTA trên 342 trang Wiki thật + 8 PNR mẫu), `guardrails.py` (kiểm chứng Infobox, chặn non-refundable, chặn quá hạn 3h đổi / 24h hoàn, kích hoạt ngoại lệ chậm `>=5h` CAAV), `planner.py`.
- [x] **E2.** Xây giao diện demo 3 tab `app/streamlit_app.py` (Tab 1: OTA AI Agent + Guardrail + Tool Trace; Tab 2: So sánh Flat RAG vs Proposed; Tab 3: Khám phá 342 trang Wiki & 1-hop KG). Chạy bằng `streamlit run app/streamlit_app.py`.
- [x] **E3.** Đánh giá OTA AI Agent trên **60 kịch bản hội thoại nghiệp vụ OTA nhiều lượt** (`data/ota_workflows/ota_scenarios_60.json`, `experiments/run_paper3_agent_eval.py`, kết quả `results/paper3/`): Proposed đạt `TCR = 100%`, `Tool Acc = 100%`, `Policy Compliance = 100%`, `Clarification Eff = 100%` (so với `No-Guardrail Agent`: `TCR 46.7%`, `Flat-RAG Agent`: `TCR 30.0%`).

---

## 5. QUY TẮC LÀM VIỆC CHUNG TRÊN GIT (CHO 2 THÀNH VIÊN)

Để tránh xung đột file khi cả Uy và Huy cùng làm:
1. **Luôn kéo code mới nhất trước khi làm:**
   ```bash
   git pull origin main
   ```
2. **Nên tách file dữ liệu theo hãng trước khi gộp** (ví dụ: `policies_vietjet.csv` & `policies_sunphuquoc.csv`, `faq_vietjet.csv` & `faq_sunphuquoc.csv`), sau đó script ingestion sẽ tự gộp thành `policies_300.csv` và `faq_100.csv` → tránh 100% lỗi merge conflict!
3. **Mỗi khi hoàn thành một hạng mục ở mục 3 hoặc mục 4:** đánh dấu `[x]` ngay trong file `PROJECT_WORKFLOW.md` này, ghi ngày hoàn thành và commit rõ nội dung:
   ```bash
   git add .
   git commit -m "data: add 50 Vietjet FAQ and crawled baggage pages"
   git push origin main
   ```
4. **Tuyệt đối không commit file `.env` (chứa API key)** hoặc file tạm Word (`~$*.docx`) — `.gitignore` đã tự chặn sẵn.
