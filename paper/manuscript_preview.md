# An Aviation Wiki-Based Semantic Knowledge Framework for Intelligent Question Answering in Online Travel Agency Systems

**Chau Uy Vu** (`vu.cu@sgu.edu.vn`) & **Luu Gia Huy** (`huy.lg@sgu.edu.vn`)  
Faculty of Information Technology, Saigon University, Ho Chi Minh City, Vietnam

> *Bản xem trước đồng bộ 1-1 với [paper/main.tex](main.tex) và file Word [Aviation_Wiki_Semantic_Knowledge_Framework_IEEE_Complete.docx](Aviation_Wiki_Semantic_Knowledge_Framework_IEEE_Complete.docx). Toàn bộ số liệu đều là **kết quả đo thật 100%** từ dữ liệu thật của Vietjet Air, Sun PhuQuoc Airways và CAAV (không còn bất kỳ placeholder `--` hay số giả định nào).*

---

## Tóm tắt số liệu đo thật đã đưa vào bài báo

### 1. Quy mô Dữ liệu Thật & Cấu trúc Wiki KB (Paper 1 — C1 & C2)
- **Crawled Airline Information (đã đo volume):** **146 trang chính sách chính thức** (`98` Sun PhuQuoc Airways + `48` Vietjet Air), **`8.41 MB`** raw HTML/JSON, **`970.9 KB`** text sạch, **`766,885`** ký tự, **`166,970`** từ, cắt thành **`376` chunks** (`600` từ / chồng `100` từ).
- **Aviation Wiki KB:** **342 trang Wiki hợp lệ** (`147` Vietjet + `185` Sun PhuQuoc + `10` CAAV; `310` active, `32` superseded), `0` lỗi nhất quán, `0` broken links, `0` temporal overlaps, `40/40` chuỗi `SUPERSEDES` chuẩn (`100%`).
- **Đồ thị tri thức:** **`442` nút Semantic Tree** (`441` cạnh phân cấp) + **`727` cạnh KG có nhãn** = **`1,168` cạnh** (1 thành phần liên thông duy nhất). Cập nhật 1 trang quy định chung CAAV tự động lan truyền trung bình tới **`52.1` chính sách phụ thuộc** (tối đa `138`, giảm **`52.1×`** công sức bảo trì OTA).

### 2. Bảng I — Đánh giá Truy xuất Tri thức (`N = 96` câu trong KB, ngân sách 5 trang công bằng)

| Method | P@1 | R@3 | R@5 | MRR | NDCG@5 | Cross-Air. Err (%) | Temp. Err (%) | Multi-Hop Cov. (%) | Lat. (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 Flat RAG (B2) | 0.344† | 0.599† | 0.705 | 0.500† | 0.587† | 19.8† | 4.2 | 60.0 | 1.3 |
| Dense Flat RAG (B3) | **0.656** | 0.722 | 0.785 | 0.728 | 0.732 | **3.1** | 1.0 | 60.0 | **0.1** |
| Hybrid Flat RAG (B4) | 0.625 | 0.748 | 0.826 | 0.725 | 0.749 | **3.1** | 2.1 | 70.0 | 1.4 |
| Wiki-Enriched Flat (C2) | 0.635 | 0.764 | 0.800 | 0.731 | 0.744 | **3.1** | 1.0 | 75.0 | 1.5 |
| Tree + Wiki (C1+C2) | 0.635 | **0.790** | 0.826 | 0.734 | 0.769 | 5.2 | **0.0** | 80.0 | 7.7 |
| **Proposed (C1+C2+C3)** | 0.635 | **0.790** | **0.856** | **0.738** | **0.778** | 5.2 | **0.0** | **85.0** | 7.8 |

*(† Khác biệt có ý nghĩa thống kê so với Proposed ở cả Paired Bootstrap & Wilcoxon, $p < 0.01$.)*

### 3. Bảng II — Đánh giá End-to-End QA (`Qwen2.5-7B-Instruct Q4`, Judge Calibration `0.81` vs `0.09`)

| Method | Ctx. P | Ctx. R | Faith. | Ans. Rel. | Fact Acc. | Halluc. (%) | Abstain ngoài KB (%) | Lat. (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Zero-Shot LLM (B1) | N/A | N/A | N/A | 0.383 | 0.194† | 36.5† | 0.0† | 7.8 |
| Dense Flat RAG (B3) | 0.225† | 0.785 | 0.702 | 0.566 | 0.536 | **0.0** | 59.1 | 7.4 |
| Hybrid Flat RAG (B4) | 0.237† | 0.832 | 0.705 | 0.549 | 0.548 | **0.0** | 54.5 | **7.0** |
| **Proposed (C1+C2+C3)** | **0.326** | **0.851** | **0.732** | **0.568** | **0.658** | 1.0 | **70.5** | 7.8 |

### 4. Phân tích tình huống thực tế (Case Studies) & Giới hạn trung thực
- **So sánh chéo (`BQ_T3_002`):** Zero-Shot bịa Sun PhuQuoc không có ký gửi; Flat RAG bỏ sót; Proposed trả lời chính xác cả 2 hãng (Vietjet Eco: chưa gồm; Sun PhuQuoc Economy Lite: 1 kiện × 23kg).
- **Bẫy thời gian (`BQ_T3_013`):** Phụ thu xăng dầu Nhật Bản ngày `15/07/2026`: Zero-Shot bịa `15.000 VND`; Flat RAG từ chối sai; Proposed khoanh đúng phiên bản `VJ_SPECIAL_GEN_INT_JP_004` (`18,200 JPY`).
- **Multi-Hop KG (`BQ_T4_008`) & Abstention (`BQ_FAQ_VJ_027`):** Proposed kéo đủ cả 2 trang CAAV miễn trừ & biểu mức bồi thường trong ngân sách 5 trang; và từ chối an toàn trên câu hỏi hàng ghế thoát hiểm ngoài KB.
- **Phân tích lỗi NLU (`BQ_T3_008`–`012`):** Cả 5 lỗi Cross-Airline của Proposed (5.2%) đến từ mệnh đề tương phản ẩn *"Hãng A thế này, vậy/còn hãng B..."* — chỉ rõ hướng cải tiến NLU ở phiên bản kế tiếp trên tập test mới độc lập.
