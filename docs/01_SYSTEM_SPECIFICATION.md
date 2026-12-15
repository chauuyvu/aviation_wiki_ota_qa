# ĐẶC TẢ KIẾN TRÚC TỔNG THỂ & LỘ TRÌNH 3 BÀI BÁO KHOA HỌC

**Đề tài tổng thể (EN):** *An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems*  
**Đề tài tổng thể (VI):** *Một mô hình tri thức ngữ nghĩa dựa trên cấu trúc Wiki cho hệ thống hỏi đáp thông minh trong lĩnh vực đại lý du lịch trực tuyến (OTA).*

> **Phạm vi tài liệu (Bước 1):** Chốt kiến trúc tổng thể một mã nguồn duy nhất phục vụ nối tiếp **3 bài báo khoa học (Paper 1 → Paper 2 → Paper 3)** có ranh giới đóng góp rạch ròi (kế thừa nhưng không trùng lặp), kèm đặc tả toán học, lược đồ dữ liệu chuẩn và giao thức thực nghiệm không thiên vị.

---

## 0. Lộ trình 3 Bài báo & Ranh giới Đóng góp (Tránh trùng lặp học thuật)

Để 3 bài báo đều có đóng góp độc lập rõ ràng và kế thừa chặt chẽ trong cùng đề tài OTA:

| Giai đoạn | Đề xuất tên bài báo | Đóng góp chính (Core Novelty) | Hệ thống / Module triển khai | Phương pháp đánh giá đặc thù |
|---|---|---|---|---|
| **Paper 1** *(Nền tảng tri thức — C1 + C2)* | *A Wiki-Based Semantic Knowledge Model for Aviation Domain Regulations in OTA Systems* | Xây dựng **Aviation Semantic Tree** ($T$) + **Wiki-Style Knowledge Representation** ($W$: Concept, Categories, Typed Infobox, Bilingual Redirects, Temporal Versioning, Typed Cross-Links sinh Lightweight KG $G$) + quy trình chuẩn hóa & kiểm định tri thức hàng không cho OTA. | `src/schema.py`, `src/semantic_tree.py`, `src/wiki_store.py`, `data/wiki_pages/` | Độ phủ & tính nhất quán của mô hình tri thức; hiệu quả định danh/truy vấn cấu trúc (Cross-Airline & Temporal Accuracy vs. Flat Document Lookup); chi phí cập nhật/bảo trì chính sách OTA; công bố bộ **Aviation Wiki KB**. |
| **Paper 2** *(Truy xuất & Hỏi đáp — C3 + C4)* | *Semantic-Aware Retrieval-Augmented Generation for Aviation Question Answering Using Wiki-Based Knowledge* | Kế thừa tri thức từ Paper 1; đề xuất pipeline **Semantic-Aware Hybrid RAG**: Hybrid NLU đa hãng/thời gian → Deterministic Tree Pruning → Constrained Hybrid Retrieval (Dense Multilingual + BM25) → Bounded 1-Hop KG Expansion → Grounded LLM Generation có trích dẫn & từ chối suy diễn. | `src/nlu.py`, `src/embeddings.py`, `src/kg_expander.py`, `src/retriever.py`, `src/generator.py`, `experiments/` | Benchmark 240 câu hỏi độc lập (4 Tier), so sánh 7 cấu hình (`Zero-Shot`, `BM25`, `Dense Flat`, `Hybrid Flat`, Ablations `C1/C2/C3`), đo 3 tầng: NLU + Retrieval + End-to-End QA (`RAGAS`, `Key-Fact Accuracy`, `Hallucination Rate`) + kiểm định thống kê. |
| **Paper 3** *(Tác tử nghiệp vụ OTA)* | *A Domain-Knowledge-Grounded AI Agent for Advisory and Operational Workflows in OTA Systems* | Kế thừa Paper 1 & 2; xây dựng **OTA AI Agent** hội thoại nhiều lượt (Multi-Turn Slot Filling + ReAct/Tool-Use + **Policy Guardrail** kiểm chứng ràng buộc trên Infobox & Temporal Rule trước khi thực thi nghiệp vụ: tra cứu PNR, tính phí đổi/hoàn vé, mua thêm hành lý, tư vấn hạng vé). | `src/agent/` (`planner.py`, `ota_tools.py`, `guardrails.py`, `dialogue_state.py`), `app/streamlit_app.py` | Bộ kịch bản hội thoại nghiệp vụ OTA nhiều lượt (60–100 workflows); đo `Task Completion Rate`, `Tool-Call Accuracy`, `Policy Compliance Rate`, `Clarification Efficiency` so với `Prompt-only Agent` và `Flat-RAG Agent`. |

> **Lưu ý chiến lược:** Bản nháp PDF bạn gửi trước đó chính là khung sơ khai của **Paper 2**. Khi hoàn thiện cả chuỗi, **Paper 1** sẽ được xây dựng làm nền tảng tri thức & bộ dữ liệu chuẩn, **Paper 2** trích dẫn trực tiếp mô hình tri thức của Paper 1 để tập trung vào Semantic-aware RAG, và **Paper 3** nâng cấp thành OTA AI Agent có khả năng tư vấn & thực thi nghiệp vụ dựa trên tri thức của Paper 1–2.

---

## 1. Chiến lược đồng bộ giữa Bảng C1–C4 và Kiến trúc Hệ thống

### 1.1. Giải quyết mâu thuẫn cốt lõi
Trong bản nháp PDF trước đó, phần *Related Work (II-B)* nêu rằng hệ thống tránh xây dựng full ontology graph nặng nề, trong khi bảng đóng góp **C1–C4** lại bao gồm cả **C2 (Wiki-style Representation)** và **C3 (Knowledge Graph + Semantic Tree + Embedding + RAG)**.

**Giải pháp thống nhất có tính thuyết phục học thuật cao nhất:**
> **Wiki-Induced Lightweight Knowledge Graph (KG nhẹ sinh trực tiếp từ cấu trúc Wiki và Cây ngữ nghĩa)**

Thay vì xây dựng ontology OWL/RDF phức tạp tốn chi phí bảo trì, hệ thống định nghĩa:
1. **C1 — Aviation Semantic Tree ($T$)** đóng vai trò **xương sống phân cấp (Taxonomic Backbone)** để thực hiện **khoanh vùng tất định (deterministic pruning)** theo Hãng bay, Nhóm dịch vụ, Hạng vé/Tuyến bay và Hiệu lực thời gian $[t_{\text{start}}, t_{\text{end}}]$.
2. **C2 — Wiki-Style Knowledge Representation ($W$)** chuẩn hóa mỗi nút tri thức thành một **Trang Wiki có cấu trúc** gồm: *Title*, *Categories*, *Infobox Attributes* (số liệu cấu trúc: số kg, mức phí, thời hạn), *Redirects/Synonyms* (từ đồng nghĩa song ngữ Việt–Anh & cách nói đời thường), *Typed Semantic Cross-Links* (liên kết có nhãn sang các trang ngoại lệ/phụ phí) và *Body*.
3. **C3 — Semantic-Aware Hybrid RAG** kết hợp đồng thời 4 nguồn tín hiệu:
   - **NLU phân tích câu hỏi đa chiều** (hỗ trợ cả câu so sánh nhiều hãng, câu thiếu từ khóa tường minh và câu có mốc thời gian);
   - **Cắt tỉa nhánh trên Cây ngữ nghĩa (Tree Pruning)** để triệt tiêu nhiễu chéo hãng và quy định hết hạn;
   - **Truy xuất Lai (Constrained Dense Multilingual Embedding + BM25)** trong không gian ứng viên đã thu hẹp;
   - **Mở rộng 1 bước có kiểm soát trên KG nhẹ (Bounded 1-Hop KG Expansion)** dọc theo các *Typed Wiki Cross-Links* để kéo các quy định liên đới (vd. quy định chất lỏng, phí quá khổ, phạt no-show) trước khi đưa vào **LLM sinh câu trả lời có căn cứ (Grounded Generation)**.
4. **C4 — Đánh giá thực nghiệm 3 tầng (NLU → Retrieval → End-to-End QA)** trên bộ dữ liệu tách biệt (không rò rỉ dữ liệu từ `SYNONYM_MAP`), so sánh công bằng với `Zero-Shot LLM`, `BM25`, `Dense Flat RAG`, `Hybrid Flat RAG` và các cấu hình **Ablation**.

### 1.2. Bảng ánh xạ chính thức C1–C4 ↔ Hệ thống ↔ Bài báo IEEE

| Mã | Đóng góp khoa học | Thành phần kỹ thuật thực tế | Module mã nguồn (Bước 2) | Mục trong bài báo |
|---|---|---|---|---|
| **C1** | **Aviation Semantic Tree Model** | Cây phân cấp 5 tầng $T=(V, E_{\text{hier}}, M)$, kế thừa thuộc tính từ nút cha, cắt tỉa nhánh theo hãng/dịch vụ/thời gian | `src/schema.py`, `src/semantic_tree.py` | Section III-B |
| **C2** | **Wiki-Style Semantic Representation** | Schema trang Wiki gồm Concept, Categories, Infobox, Redirects/Synonyms, Typed Cross-Links; lưu trữ JSON/SQLite/PostgreSQL | `src/schema.py`, `src/wiki_store.py`, `data/wiki_pages/` | Section III-C |
| **C3** | **Semantic-Aware Hybrid RAG** | Hybrid NLU + Tree Pruning + Constrained Dense (`multilingual-e5` / `bge-m3`) & BM25 + 1-Hop KG (`NetworkX`) + Grounded LLM | `src/nlu.py`, `src/retriever.py`, `src/kg_expander.py`, `src/generator.py` | Section III-D, III-E |
| **C4** | **Multi-Tier Experimental Evaluation** | Benchmark 240 câu hỏi độc lập (4 Tier), 7 hệ thống so sánh (Baseline + Ablation), bộ độ đo 3 tầng + kiểm định thống kê | `data/benchmark/`, `experiments/run_eval.py`, `experiments/ragas_eval.py` | Section IV |

---

## 2. Đặc tả toán học chuẩn (dùng trực tiếp cho Section III bài báo)

### 2.1. Mô hình Cây Ngữ Nghĩa Hàng Không (C1)

Ta biểu diễn kho chính sách hàng không dưới dạng một cây có gốc và có hướng kèm siêu dữ liệu:

$$T = (V, E_{\text{hier}}, M)$$

Trong đó:
- $V = V_{\text{int}} \cup V_{\text{leaf}}$ là tập đỉnh, phân thành 5 tầng phân cấp rõ ràng:
  - **Level 0 (Root):** `aviation` — gốc miền tri thức hàng không.
  - **Level 1 (Carrier / Authority):** Các hãng bay (`vietnam_airlines`, `vietjet_air`, `bamboo_airways`, `vietravel_airlines`) và quy định chung của cơ quan quản lý (`caav_general` — Cục Hàng không Việt Nam).
  - **Level 2 (Service Domain):** Nhóm nghiệp vụ (`carry_on_baggage`, `checked_baggage`, `ticket_refund`, `ticket_change`, `checkin_policy`, `special_rules`).
  - **Level 3 (Condition / Fare Tier):** Phân hạng vé hoặc điều kiện áp dụng (`economy_saver`, `economy_flex`, `business`, `domestic`, `international`, `general`).
  - **Level 4 (Atomic Policy Leaf — $V_{\text{leaf}}$):** Các nút lá chứa phiên bản chính sách cụ thể theo thời gian.
- $E_{\text{hier}} \subseteq V_{\text{int}} \times V$ là tập cạnh cha–con bảo toàn ngữ cảnh phân loại. Đường dẫn phân cấp của nút $v$ ký hiệu là $\text{Path}(v) = (v_0, v_1, \dots, v_d = v)$.
- $M(v)$ là bộ siêu dữ liệu gắn với mỗi nút lá $v \in V_{\text{leaf}}$:

$$M(v) = \langle \text{airline}(v),\; \text{service}(v),\; \text{fare}(v),\; \text{route}(v),\; t_{\text{start}}(v),\; t_{\text{end}}(v),\; \text{status}(v) \rangle$$

với $[t_{\text{start}}(v), t_{\text{end}}(v)]$ là khoảng thời gian hiệu lực (định dạng `YYYY-MM-DD` hoặc năm hiệu lực) và $\text{status}(v) \in \{\text{active}, \text{superseded}\}$.

### 2.2. Biểu diễn Tri thức theo Cấu trúc Wiki & KG nhẹ (C2)

Mỗi nút $v \in V$ được biểu diễn bằng một **Trang Wiki có cấu trúc**:

$$W(v) = \langle \text{id}_v,\; \text{title}_v,\; \mathcal{C}_v,\; \mathcal{A}_v,\; \mathcal{S}_v,\; \mathcal{L}_v,\; \text{body}_v \rangle$$

- $\mathcal{C}_v$: Tập *Categories* phân loại đa chiều (vd. `["Baggage", "Domestic", "Vietjet Air"]`).
- $\mathcal{A}_v$: *Infobox* gồm các cặp khóa–giá trị có kiểu hóa (vd. `weight_limit_kg: 12.0`, `fee_vnd: 360000`, `counter_close_min: 40`, `refundable: false`) giúp LLM đối chiếu số liệu chính xác và hỗ trợ kiểm thử `Numeric Fact Accuracy`.
- $\mathcal{S}_v$: Tập *Redirects / Synonyms* chứa các tên gọi đồng nghĩa, viết tắt và cách diễn đạt song ngữ (vd. `"VNA"`, `"hãng quốc gia"`, `"SkyBoss"`, `"hành lý xách tay"`, `"carry-on"`).
- $\mathcal{L}_v \subseteq \{v\} \times \mathcal{R} \times V$: Tập liên kết ngữ nghĩa có nhãn hướng sang các trang Wiki liên quan, với tập loại quan hệ:
  $$\mathcal{R} = \{\texttt{requires},\; \texttt{related\_fee},\; \texttt{has\_exception},\; \texttt{supersedes},\; \texttt{governed\_by},\; \texttt{see\_also}\}$$

Từ tập trang Wiki và cây $T$, **Đồ thị Tri thức nhẹ (Lightweight Knowledge Graph)** được sinh tự động:

$$G = (V,\; E_{\text{hier}} \cup E_{\text{rel}}), \qquad E_{\text{rel}} = \bigcup_{v \in V} \mathcal{L}_v$$

Văn bản ngữ cảnh hóa dùng để mã hóa vector cho mỗi nút lá $v$ kết hợp cả vị trí cây, tiêu đề, infobox và nội dung:

$$c_v = \text{Serialize}\big(\text{Path}(v),\; \text{title}_v,\; \mathcal{A}_v,\; \text{body}_v\big), \qquad \mathbf{e}_v = \text{Enc}(c_v) \in \mathbb{R}^d$$

### 2.3. Pipeline Semantic-Aware Hybrid RAG (C3)

#### Bước 1 — Hiểu câu hỏi đa chiều (Hybrid NLU)
Với câu hỏi $q$ gửi tại thời điểm $t_q$, mô-đun NLU trích xuất cấu trúc:

$$E(q) = \langle \mathcal{A}_q,\; \mathcal{S}_q,\; \mathcal{F}_q,\; r_q,\; t_{\text{ref}},\; \text{intent}(q) \rangle$$

Khác với bản prototype chỉ trích đúng 1 hãng (gây lỗi ở câu so sánh chéo), ở đây:
- $\mathcal{A}_q \subseteq \text{Airlines}$ là **tập các hãng mục tiêu** (phân biệt rõ hãng mục tiêu cần hỏi với hãng chỉ nhắc để làm nền so sánh, hoặc lấy cả 2 hãng nếu câu hỏi yêu cầu so sánh trực tiếp).
- $\mathcal{S}_q \subseteq \text{Services}$ và $\mathcal{F}_q \subseteq \text{FareClasses}$ cho phép biểu diễn câu hỏi nhiều điều kiện.
- $t_{\text{ref}}$ mặc định là $t_q$ (năm hiện hành `2026`), hoặc năm lịch sử nếu câu hỏi nhắc rõ (vd. `"quy định cũ năm 2023"`).
- $\text{intent}(q) \in \{\texttt{single\_policy},\; \texttt{multi\_condition},\; \texttt{comparative},\; \texttt{temporal\_diff},\; \texttt{exception\_or\_fee}\}$.

#### Bước 2 — Cắt tỉa Cây Ngữ Nghĩa tất định (Semantic Tree Pruning — sửa Equation 1)
Không gian ứng viên lá được khoanh vùng tất định:

$$V_{\text{cand}} = P(T, E(q), t_{\text{ref}}) = \left\{ v \in V_{\text{leaf}} \;\middle|\; \text{Match}_{\text{tree}}(v, E(q)) \;\land\; t_{\text{start}}(v) \le t_{\text{ref}} \le t_{\text{end}}(v) \right\} \tag{1}$$

trong đó điều kiện khớp phân cấp $\text{Match}_{\text{tree}}(v, E(q))$ kiểm tra:
- Nếu $\mathcal{A}_q \neq \emptyset$: $\text{airline}(v) \in \mathcal{A}_q \cup \{\texttt{caav\_general}\}$;
- Nếu $\mathcal{S}_q \neq \emptyset$: $\text{service}(v) \in \mathcal{S}_q$;
- Nếu $\mathcal{F}_q \neq \emptyset$: $\text{fare}(v) \in \mathcal{F}_q \cup \{\texttt{general}\}$.

**Cơ chế Fallback có kiểm soát (Hierarchical Relaxation):** Nếu $V_{\text{cand}} = \emptyset$ (do câu hỏi quá hẹp hoặc NLU trích dư ràng buộc hạng vé), hệ thống tự động nới lỏng từ tầng sâu nhất lên tầng nông hơn theo thứ tự: bỏ lọc `fare` → bỏ lọc `service`, nhưng **luôn giữ ràng buộc `airline` và `temporal`** để bảo vệ tính đúng hãng và đúng thời điểm.

#### Bước 3 — Xếp hạng Lai trong Không gian Thu hẹp (Constrained Hybrid Retrieval — sửa Equation 2)
Với mỗi ứng viên $v \in V_{\text{cand}}$, độ phù hợp kết hợp tương đồng vector dày (dense multilingual embedding) và khớp từ khóa chuẩn hóa BM25:

$$\text{Score}(q, v) = \alpha \cdot \frac{\mathbf{e}_q \cdot \mathbf{e}_v}{\|\mathbf{e}_q\| \, \|\mathbf{e}_v\|} + (1 - \alpha) \cdot \widetilde{\text{BM25}}(q, c_v), \qquad \forall v \in V_{\text{cand}} \tag{2}$$

với $\alpha \in [0, 1]$ (mặc định $\alpha = 0.7$, có thể khảo sát độ nhạy trong thực nghiệm), $\mathbf{e}_q = \text{Enc}(q_{\text{norm}})$, và $\widetilde{\text{BM25}} \in [0, 1]$ là điểm BM25 chuẩn hóa min–max trong $V_{\text{cand}}$. Chọn tập $V_{\text{top-}k} = \operatorname{TopK}_{v \in V_{\text{cand}}}(\text{Score}(q, v))$.

#### Bước 4 — Mở rộng 1 bước trên KG nhẹ (Bounded 1-Hop KG Expansion — Equation 3)
Để trả lời chính xác các câu hỏi liên đới (vd. mang hành lý xách tay có chứa chất lỏng, hành lý quá khổ, hoặc đổi vé sát giờ dính phí no-show), hệ thống mở rộng có kiểm soát tối đa $m$ nút láng giềng 1-hop ($m \le 2$) từ $V_{\text{top-}k}$:

$$V_{\text{exp}} = \left\{ u \in V \;\middle|\; \exists v \in V_{\text{top-}k},\; (v, r, u) \in E_{\text{rel}},\; \text{Sim}(\mathbf{e}_q, \mathbf{e}_u) \ge \tau_{\text{kg}},\; t_{\text{start}}(u) \le t_{\text{ref}} \le t_{\text{end}}(u) \right\} \tag{3}$$

Tập ngữ cảnh cuối cùng đưa vào LLM là $V_{\text{ctx}} = V_{\text{top-}k} \cup \operatorname{TopM}(V_{\text{exp}})$. Điều kiện ngưỡng $\tau_{\text{kg}}$ đảm bảo KG **chỉ kích hoạt khi câu hỏi thực sự cần thông tin liên đới**, tránh làm loãng ngữ cảnh ở các câu hỏi đơn (Tier 1).

#### Bước 5 — Sinh câu trả lời có căn cứ (Grounded LLM Generation)
Mỗi nút $v \in V_{\text{ctx}}$ được định dạng thành khối ngữ cảnh có cấu trúc:
`[ID] | Path: ... | Valid: ... | Infobox: {...} | Rule: ... | Linked via <relation>: ...`
LLM được ràng buộc bằng prompt:
1. Chỉ sử dụng dữ kiện trong $V_{\text{ctx}}$;
2. Trích dẫn rõ `[concept_id]` và mốc thời gian hiệu lực cho từng khẳng định;
3. Đối chiếu chính xác số liệu từ `Infobox` (số kg, mức phí VND, thời hạn phút/giờ);
4. Từ chối trả lời (*abstention*) nếu ngữ cảnh không đủ căn cứ.

---

## 3. Giao thức Thực nghiệm Chuẩn & Chống Thiên vị (C4)

### 3.1. Bộ dữ liệu Tri thức (Aviation Wiki Corpus)
- **Phạm vi:** 4 hãng bay thương mại Việt Nam (`Vietnam Airlines`, `Vietjet Air`, `Bamboo Airways`, `Vietravel Airlines`) + quy định chung `CAAV`.
- **Cấu trúc quy mô mục tiêu:**
  - **120 nút lá chính sách cốt lõi** (4 hãng × 5 dịch vụ × 3 hạng vé × 2 giai đoạn `2025–2026` active và `2022–2024` superseded).
  - **30–40 trang Wiki khái niệm/ngoại lệ & phụ phí** (dùng chung toàn ngành hoặc riêng từng hãng): quy định chất lỏng 100ml/1L, kích thước hành lý xách tay/ký gửi, biểu phí hành lý quá khổ/quá cân, phí `no-show`, chính sách `credit shell` / voucher bảo lưu, giấy tờ tùy thân khi check-in, thời gian đóng cửa khởi hành (`boarding_gate_close`), hành lý đặc biệt (dụng cụ thể thao/golf, pin lithium), chênh lệch giá vé (`fare_difference_rule`), thời gian xử lý hoàn tiền (`refund_processing_time`).
  - **Tổng cộng:** ~**150–160 trang Wiki lá/khái niệm** được tổ chức dưới **~200+ nút Semantic Tree** (tính cả các nút trung gian Level 0–3) và **~300+ cạnh KG có nhãn**.
- **Ngôn ngữ nhất quán:** Tất cả nội dung chính sách viết bằng **tiếng Việt đầy đủ, rõ ràng** (kèm thuật ngữ tiếng Anh chuyên ngành tự nhiên trong thực tế như *Economy Saver*, *SkyBoss*, *Check-in*, *No-show*) để đảm bảo các Baseline (BM25 / Dense Flat RAG) **không bị bất lợi giả tạo do lệch ngôn ngữ**.

### 3.2. Bộ Benchmark Truy vấn Độc lập ($N = 240$ câu hỏi, 4 Tier × 60 câu)
**Nguyên tắc chống rò rỉ dữ liệu (Anti-Data-Leakage Protocol):**
- Tuyệt đối **không sinh câu hỏi bằng cách thay thế máy móc từ `SYNONYM_MAP`** của hệ thống.
- Mỗi câu hỏi được thiết kế đa dạng về cú pháp tự nhiên (ngôn ngữ khách hàng thật: hỏi tắt, đảo ngữ, bối cảnh chuyến bay thực tế, không nêu thẳng tên hạng vé mà mô tả tình huống).
- Gán nhãn đầy đủ Ground Truth: `gt_primary_ids` (nút lá chính), `gt_kg_ids` (nút KG cần có ở Tier 4), `gt_airline(s)`, `gt_service(s)`, `gt_fare`, `gt_ref_year`, `gt_intent`, và `gt_answer` + `gt_key_facts` (danh sách số liệu/sự kiện bắt buộc phải đúng trong câu trả lời).

| Tier | Tên nhóm truy vấn | Số lượng | Đặc trưng thử thách |
|---|---|---:|---|
| **Tier 1** | Single-Condition Direct | 60 | Câu hỏi rõ 1 hãng, 1 dịch vụ, 1 hạng vé, hiệu lực hiện hành (2026) |
| **Tier 2** | Multi-Condition & Colloquial | 60 | Cách hỏi tự nhiên/đời thường, từ đồng nghĩa ngoài từ điển cứng, ẩn hạng vé (*"vé rẻ nhất"*, *"bay hạng cao nhất"*), nhiều điều kiện |
| **Tier 3** | Temporal & Cross-Airline Traps | 60 | Hỏi quy định cũ (2023) vs mới (2026), bẫy nhắc hãng đối thủ trước (*"Hồi trước đi VNA được 12kg, giờ đổi sang Vietjet hạng phổ thông tiết kiệm thì sao?"*), và câu hỏi so sánh 2 hãng |
| **Tier 4** | Multi-Hop KG Exceptions & Fees | 60 | Đòi hỏi đồng thời chính sách gốc + trang liên kết KG 1-hop (vd. hỏi hành lý xách tay + mang nước hoa 150ml; đổi vé + lỡ chuyến `no-show`; ký gửi + quá cân/quá khổ) |

### 3.3. Ma trận 7 Hệ thống So sánh (Fair Baselines + Full Ablation)
Tất cả các hệ thống có dùng Embedding hoặc LLM đều dùng **chung một mô hình Embedding đa ngôn ngữ** và **chung một LLM backbone** (cùng `temperature = 0.0`, cùng `top_k`):

1. **B1 — Zero-Shot LLM:** Hỏi thẳng LLM không truy xuất ngoài.
2. **B2 — BM25 Flat RAG:** Truy xuất từ vựng BM25 trên tập văn bản phẳng + LLM.
3. **B3 — Dense Flat RAG:** Chunking phẳng + Dense Multilingual Embedding + cosine similarity + LLM.
4. **B4 — Hybrid Flat RAG (BM25 + Dense):** Kết hợp BM25 + Dense bằng điểm tổ hợp / RRF trên tập phẳng + LLM (baseline mạnh chuẩn công nghiệp).
5. **A1 — Wiki-Enriched Flat RAG (C2 only):** Dùng biểu diễn Wiki có cấu trúc + Infobox + Synonyms nhưng **chưa có Semantic Tree pruning và KG**.
6. **A2 — Semantic Tree + Wiki RAG (C1 + C2):** Có NLU + cắt tỉa cây ngữ nghĩa + truy xuất lai, **chưa bật 1-Hop KG Expansion**.
7. **P — Proposed Semantic-Aware RAG (Full C1 + C2 + C3):** Đầy đủ Wiki + Semantic Tree Pruning + Constrained Hybrid Retrieval + Bounded 1-Hop KG Expansion + Grounded LLM.

### 3.4. Bộ độ đo 3 tầng (đáp ứng trọn vẹn C4)

1. **Tầng 1 — Đánh giá Hiểu câu hỏi (NLU Quality):**
   - `Airline F1`, `Service F1`, `Fare Class F1`, `Temporal Accuracy (%)`, `Intent Accuracy (%)`.
2. **Tầng 2 — Đánh giá Truy xuất Tri thức (Retrieval Quality):**
   - `Precision@1`, `Recall@3`, `Recall@5`, `MRR`, `NDCG@5`.
   - `Cross-Airline Error Rate (%)` (tỉ lệ top-1 trả sai hãng).
   - `Temporal Error Rate (%)` (tỉ lệ top-1 trả sai giai đoạn hiệu lực).
   - `Multi-Hop Coverage (%)` (tỉ lệ câu Tier 4 truy xuất đủ cả nút chính lẫn nút KG liên đới).
   - `Retrieval Latency (ms)`.
3. **Tầng 3 — Đánh giá Chất lượng Câu trả lời (End-to-End QA):**
   - Bộ chỉ số **RAGAS**: `Context Precision`, `Context Recall`, `Faithfulness`, `Answer Relevancy`.
   - `Key-Fact / Numeric Accuracy (%)`: kiểm tra tự động + chấm chéo xem câu trả lời có nêu đúng số kg, mức phí VND, thời hạn phút/giờ hay không.
   - `Hallucination Rate (%)`: tỉ lệ câu trả lời đưa ra số liệu sai hãng, sai năm hoặc bịa đặt ngoài ngữ cảnh.
   - `End-to-End Latency (s)`.
4. **Kiểm định thống kê:** Paired Bootstrap Resampling (10,000 lần) / Wilcoxon signed-rank test trên từng cặp `(Proposed vs. Hybrid Flat RAG)` và `(Proposed vs. Dense Flat RAG)` để báo cáo mức ý nghĩa thống kê ($p < 0.01$).

---

## 4. Lựa chọn Công nghệ & Cấu trúc Thư mục Dự án (phù hợp môi trường hiện tại)

Qua kiểm tra môi trường Python cục bộ (`Python 3.12.7`, `Pydantic 2.13.4`, `NetworkX`, `PyTorch CPU`, `Streamlit`, `scikit-learn`, `pandas`, `numpy`):
- **Vector Embedding (chạy tốt trên CPU hoặc API):**
  - *Chế độ Local (miễn phí, tái lập 100%):* `intfloat/multilingual-e5-small` (118M params, 384-dim, hỗ trợ tiếng Việt xuất sắc, chạy nhanh trên CPU) hoặc `paraphrase-multilingual-MiniLM-L12-v2`.
  - *Chế độ API (tùy chọn):* Gemini Embedding (`gemini-embedding-001`) hoặc OpenAI `text-embedding-3-small`.
- **Vector Storage:** Module trừu tượng `VectorStore` hỗ trợ đồng thời **In-memory NumPy/FAISS** (nhẹ, chạy thực nghiệm nhanh, tái lập ngay trên mọi máy) và **PostgreSQL + `pgvector`** (khi chạy hệ thống production/demo đồ án).
- **Knowledge Graph:** `NetworkX` (`DiGraph`) xuất/nhập trực tiếp từ Wiki JSON, hỗ trợ vẽ subgraph trực quan.
- **LLM Backbone:** Thiết kế giao diện `LLMClient` thống nhất hỗ trợ **Gemini API**, **OpenAI-compatible API**, hoặc **Ollama local** (`qwen2.5:7b` / `llama3.1:8b`).

```text
aviation-wiki-ota-framework/
├── docs/
│   └── 01_SYSTEM_SPECIFICATION.md          # Đặc tả tổng thể 3 Paper & kiến trúc C1-C4
├── src/
│   ├── schema.py                           # [Paper 1-3] Pydantic v2 models (Tree, Wiki, KG, RAG, Eval)
│   ├── semantic_tree.py                    # [Paper 1] C1: Aviation Semantic Tree, kế thừa & pruning
│   ├── wiki_store.py                       # [Paper 1] C2: Wiki KB Store, Validator, Redirects & KG (NetworkX)
│   ├── embeddings.py                       # [Paper 2] Dense Multilingual Embedding + BM25 + VectorStore
│   ├── nlu.py                              # [Paper 2] Hybrid NLU (đa hãng, so sánh, thời gian, intent)
│   ├── kg_expander.py                      # [Paper 2] C3: Bounded 1-Hop Lightweight KG Expansion
│   ├── retriever.py                        # [Paper 2] 7 cấu hình Retrieval (Baselines + Ablations + Proposed)
│   ├── generator.py                        # [Paper 2] Grounded LLM Generator + Citation & Abstention
│   ├── pipeline.py                         # [Paper 2] Pipeline Semantic-Aware Hybrid RAG end-to-end
│   └── agent/                              # [Paper 3] OTA Domain-Knowledge-Grounded AI Agent
│       ├── dialogue_state.py               # Quản lý hội thoại nhiều lượt & slot filling
│       ├── ota_tools.py                    # Công cụ nghiệp vụ OTA (PNR, tính phí đổi/hoàn, hành lý)
│       ├── guardrails.py                   # Policy Guardrail kiểm chứng Infobox & Temporal Rule
│       └── planner.py                      # ReAct / Plan-and-Execute OTA Agent
├── data/
│   ├── wiki_pages/                         # [Paper 1] ~160 trang Wiki chính sách & ngoại lệ chuẩn hóa
│   ├── benchmark/                          # [Paper 2] 240 câu hỏi độc lập (4 Tier) có ground truth đầy đủ
│   └── ota_workflows/                      # [Paper 3] 60-100 kịch bản hội thoại nghiệp vụ OTA nhiều lượt
├── experiments/
│   ├── run_paper1_kb_eval.py               # [Paper 1] Đánh giá chất lượng KB, độ phủ KG & truy vấn cấu trúc
│   ├── run_paper2_retrieval_eval.py        # [Paper 2] Đánh giá NLU + Retrieval + Ablation + Kiểm định thống kê
│   ├── run_paper2_e2e_rag_eval.py          # [Paper 2] Đánh giá End-to-End QA (RAGAS + Key-Fact + Hallucination)
│   ├── run_paper3_agent_eval.py            # [Paper 3] Đánh giá OTA Agent (TCR, Tool Accuracy, Policy Compliance)
│   └── generate_paper_artifacts.py         # Sinh bảng LaTeX & biểu đồ chuẩn IEEE (300 DPI)
├── app/
│   └── streamlit_app.py                    # Demo trực quan Wiki Tree + KG Subgraph + RAG + OTA Agent
└── paper/
    ├── paper1_wiki_knowledge_model/        # Bài báo 1 (LaTeX IEEE)
    ├── paper2_semantic_aware_rag/          # Bài báo 2 (LaTeX IEEE - nâng cấp từ bản PDF hiện tại)
    └── paper3_ota_ai_agent/                # Bài báo 3 (LaTeX IEEE)
```

---

## 5. Danh sách lỗi cần khắc phục trên bản PDF hiện tại (cho Bước 3)

1. **Sửa lỗi font Equation (1) & (2) ở Trang 2:** Viết lại hoàn toàn bằng LaTeX chuẩn IEEEtran (`amsmath`), sửa toàn bộ ký hiệu nội dòng (`V_leaf` → $V_{\text{leaf}}$, `e_i = Enc(c_i)` → $\mathbf{e}_i = \text{Enc}(c_i)$).
2. **Xóa toàn bộ ghi chú placeholder & số giả định ở Trang 3:** Thay thế *"(update with exact project counts)"*, *"(illustrative target benchmarks; replace with measured system metrics)"* và toàn bộ **Table I** bằng số liệu đo thật từ Bước 2.
3. **Đồng bộ nội dung C1–C4:** Bổ sung mục **III-C (Wiki-Style Representation & Lightweight KG)** và giải thích rõ cách KG nhẹ được sinh từ Wiki cross-links mà không cần ontology nặng.
4. **Bổ sung tính tái lập (Reproducibility):** Ghi rõ tên model Embedding, LLM backbone, `temperature`, `top_k`, $\alpha$, $\tau_{\text{kg}}$, cấu hình phần cứng và kích thước bộ dữ liệu thật.
5. **Bổ sung hình vẽ & bảng phân tích sâu:** Thêm Figure 1 (Kiến trúc hệ thống tổng thể), Figure 2 (Ví dụ cây ngữ nghĩa + 1-hop KG), Table II (Kết quả theo 4 Tier & Ablation Study), Table III (Phân tích lỗi NLU / Cross-Airline / Temporal / Multi-Hop).
6. **Kiểm chứng toàn bộ tài liệu tham khảo:** Xác minh lại thông tin xuất bản chính xác của Reference [1] (Huang et al., *ACM TOIS*, 2025) và bổ sung các trích dẫn nền tảng cho BM25, Multilingual Dense Embeddings và Hybrid RAG.
