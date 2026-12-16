# QUY TRÌNH LÀM VIỆC, TIẾN ĐỘ HIỆN TẠI & KẾ HOẠCH HOÀN THÀNH BÁO CÁO

**Đề tài tổng thể:** *An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems*  
**Thành viên thực hiện:** Vũ Châu Uy (`chauuyvu`) & Lưu Gia Huy (`huy1108-h`)  
**Repository:** https://github.com/chauuyvu/aviation_wiki_ota_qa  
**Cập nhật lần cuối:** 2026-12-15

> **Mục đích file này:** Giúp cả 2 thành viên nhìn vào là biết ngay **dự án đang dừng ở bước nào**, **phần nào đã xong**, **phần nào chưa làm**, **quy chuẩn thu thập dữ liệu thật**, và **lộ trình các việc cần làm tiếp theo để hoàn thiện báo cáo & 3 bài báo**.  
> **Bản giao diện tương tác (mở trực tiếp trên trình duyệt để tick checkbox, chỉnh sửa mục chưa làm & kiến thức hướng dẫn):** Mở file [**`PROJECT_WORKFLOW.html`**](PROJECT_WORKFLOW.html) sau khi `git pull`.

---

## 1. CHECKPOINT HIỆN TẠI (ĐANG ĐỨNG Ở ĐÂU?)

```text
[XONG] Bước 1: Đặc tả kiến trúc C1-C4, Schema Pydantic, Khung bài báo IEEE & Đẩy GitHub
   │
[XONG MỘT PHẦN] Bước 2A-Prototype: Lõi code Semantic Tree (C1) + Wiki Store & KG (C2) + Validator (đang chạy trên 156 trang mẫu 4 hãng)
   │
   ▼  ◄◄◄ HIỆN TẠI ĐANG DỪNG TẠI ĐÂY (CHƯA LÀM)
[CHƯA LÀM] Bước 2A-Real: TỰ THU THẬP DỮ LIỆU THẬT (Vietjet Air & Sun PhuQuoc Airways: 300 Policies + 100 FAQ + Crawled Info)
   │
[CHƯA LÀM] Bước 2B: Ingestion Pipeline + Volume Profiler + Nạp dữ liệu thật vào Wiki KB & Semantic Tree
   │
[CHƯA LÀM] Bước 2C: Xây dựng Semantic-Aware Hybrid RAG (C3) + Chạy thực nghiệm 7 hệ thống & RAGAS (C4)
   │
[CHƯA LÀM] Bước 2D: Đổ số liệu thật + Biểu đồ vào bài báo IEEE (paper/main.tex) & Hoàn thiện báo cáo
   │
[CHƯA LÀM] Bước 3: Mở rộng OTA AI Agent (Paper 3) & Demo giao diện Streamlit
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

## 3. PHẦN ĐANG TỚI — KẾ HOẠCH TỰ THU THẬP DỮ LIỆU THẬT (CHƯA LÀM)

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

### Giai đoạn A — Chuẩn hóa & Nạp Dữ liệu Thật (ngay sau khi thu thập xong)
- [ ] **A1.** Viết `src/ingest/volume_profiler.py`: tự động quét `data/raw/crawled/`, thống kê chính xác **volume** (số trang, dung lượng KB/MB, tổng số từ/token, số đoạn/chunk theo từng hãng) để thay thế dòng *"volume to be measured"* trong báo cáo.
- [ ] **A2.** Viết `src/ingest/build_real_wiki_kb.py`: chuyển hóa `300 policy records` + dữ liệu crawl + CAAV thành bộ **Aviation Wiki KB thật** (chuẩn `WikiPolicyPage` có Infobox, Redirects, Temporal metadata, Typed KG links).
- [ ] **A3.** Cập nhật `src/schema.py` & `src/build_kb.py` theo đúng hệ hạng vé thật của **Vietjet Air** (`eco, deluxe, skyboss, skyboss_business`) và **Sun PhuQuoc Airways** (`economy_lite, economy_classic, economy_flex, economy_plus, business`).
- [ ] **A4.** Chạy lại `experiments/run_paper1_kb_eval.py` trên dữ liệu thật → xuất bảng thống kê Paper 1 thật (Tree nodes, KG edges, Consistency Audit = 0 lỗi, Maintenance Locality, Structured Resolution).

### Giai đoạn B — Xây dựng Hệ thống Semantic-Aware Hybrid RAG (C3)
- [ ] **B1.** Cài đặt `src/embeddings.py`: tích hợp **Multilingual Dense Embedding thật** (`intfloat/multilingual-e5-small` hoặc `BAAI/bge-m3` / Gemini Embedding) + **BM25** (`rank-bm25`) + VectorStore (FAISS / `pgvector`).
- [ ] **B2.** Cài đặt `src/nlu.py`: **Hybrid NLU** trích xuất đa hãng (xử lý được câu so sánh chéo giữa Vietjet Air và Sun PhuQuoc Airways), dịch vụ, hạng vé, tuyến bay, mốc thời gian và intent.
- [ ] **B3.** Cài đặt `src/kg_expander.py`: **Bounded 1-Hop Lightweight KG Expansion** (Eq. 3) có ngưỡng tương đồng $\tau_{\text{kg}}$ và lọc thời gian hiệu lực.
- [ ] **B4.** Cài đặt `src/retriever.py`: cài đặt đầy đủ **6 hệ thống retrieval** (`BM25 Flat`, `Dense Flat`, `Hybrid Flat`, `Wiki-Enriched Flat C2`, `Tree + Wiki C1+C2`, `Full Proposed C1+C2+C3`).
- [ ] **B5.** Cài đặt `src/generator.py` & `src/pipeline.py`: **Grounded LLM Generation** (Gemini API / Ollama local) có trích dẫn `[page_id]`, đối chiếu Infobox và cơ chế từ chối suy diễn (*abstention*).

### Giai đoạn C — Thực nghiệm Chặt chẽ & Đánh giá C4 (lấy số liệu thật cho báo cáo)
- [ ] **C1.** Xây bộ **Benchmark đánh giá độc lập** từ **100 FAQ thật** + bổ sung các câu hỏi kiểm thử nâng cao (câu hỏi nhiều điều kiện, bẫy so sánh chéo Vietjet vs Sun PhuQuoc, bẫy thời gian, câu hỏi multi-hop KG).
- [ ] **C2.** Chạy `experiments/run_paper2_retrieval_eval.py`: đo đầy đủ **NLU Metrics** (`Airline/Service/Fare F1`, `Temporal Acc`, `Intent Acc`) và **Retrieval Metrics** (`P@1`, `R@3`, `MRR`, `NDCG@5`, `Cross-Airline Err`, `Temporal Err`, `Multi-Hop Coverage`, `Latency`) + kiểm định thống kê (*Paired Bootstrap / Wilcoxon*, $p < 0.01$).
- [ ] **C3.** Chạy `experiments/run_paper2_e2e_rag_eval.py`: đánh giá **End-to-End QA** so sánh `Zero-Shot LLM`, `Dense Flat RAG`, `Hybrid Flat RAG`, và `Proposed` theo **RAGAS** (`Context Precision`, `Context Recall`, `Faithfulness`, `Answer Relevancy`), `Numeric/Key-Fact Accuracy (%)` và `Hallucination Rate (%)`.
- [ ] **C4.** Viết `experiments/generate_paper_artifacts.py`: tự động xuất bảng LaTeX và biểu đồ chất lượng cao (300 DPI: so sánh theo Tier, Ablation Study, phân tích độ nhạy $\alpha$ và $\tau_{\text{kg}}$).

### Giai đoạn D — Hoàn thiện Báo cáo & Bản thảo Bài báo (Paper 1 & Paper 2)
- [ ] **D1.** Cập nhật toàn bộ số liệu đo thật (dữ liệu thật + volume crawl thật + Table I, Table II, Table III) vào `paper/main.tex` (xóa hoàn toàn ký hiệu `--`).
- [ ] **D2.** Tách bản thảo riêng cho **Paper 1** (*Wiki-based Semantic Knowledge Model*) và **Paper 2** (*Semantic-aware RAG*) để nộp độc lập không trùng lặp đóng góp.
- [ ] **D3.** Dọn file thử nghiệm cũ (`run_aviation_experiment.py`, `experiment_*.csv`) vào `archive/` sau khi hoàn tất thực nghiệm thật.
- [ ] **D4.** Biên dịch PDF hoàn chỉnh trên Overleaf, rà soát hình vẽ, phân tích lỗi định tính (Case Studies) và kiểm tra toàn bộ tài liệu tham khảo.

### Giai đoạn E — Mở rộng tương lai cho Paper 3 (OTA AI Agent)
- [ ] **E1.** Xây `src/agent/` gồm: `dialogue_state.py` (hội thoại nhiều lượt & hỏi lại slot thiếu), `ota_tools.py` (tra cứu PNR giả lập, tính phí đổi/hoàn vé, tính phí mua thêm hành lý), `guardrails.py` (kiểm chứng luật Infobox trước khi thực thi), `planner.py`.
- [ ] **E2.** Xây giao diện demo `app/streamlit_app.py` hiển thị trực quan: Semantic Tree routing + 1-hop KG subgraph + câu trả lời có trích dẫn (so sánh song song với Flat RAG).
- [ ] **E3.** Đánh giá OTA AI Agent trên 60–100 kịch bản hội thoại nhiều lượt (`Task Completion Rate`, `Tool-Call Accuracy`, `Policy Compliance Rate`).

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
