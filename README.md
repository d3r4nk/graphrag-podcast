# GraphRAG Podcast: Xây dựng hệ thống hỏi đáp trên bản ghi podcast sử dụng đồ thị tri thức và tóm tắt cộng đồng

## Thông tin học phần và đề tài

- **Tên học phần:** Hệ thống thông minh
- **Lớp học phần:** 22Nh10
- **Tên đề tài (bài báo):** GraphRAG Podcast: Xây dựng hệ thống hỏi đáp trên bản ghi podcast sử dụng đồ thị tri thức và tóm tắt cộng đồng (*From Local to Global: A Graph RAG Approach to Query-Focused Summarization*)

## Thành viên

| Họ tên | GitHub username | GitHub ID |
|---|---|---:|
| Tôn Thất Bảo Văn | [d3r4nk](https://github.com/d3r4nk) | 144642927 |
| Nguyễn Duy Phúc | [phucNguyen611](https://github.com/phucNguyen611) | 276226456 |

Dự án tái lập một phần Thí nghiệm 1 của bài *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* trên bản chép lời podcast tiếng Anh của BenchmarkQED.

## Nguồn dữ liệu

Dữ liệu podcast đặt trong `data/raw/podcast/`. Mỗi tệp JSON cần có trường `text` dạng chuỗi; trường `episode` là tùy chọn, nếu thiếu chương trình dùng tên tệp làm tiêu đề. Có thể tải dữ liệu bằng môi trường ảo bên ngoài dự án khi đang ở thư mục gốc repo:

```powershell
python -m venv "$env:TEMP\bqed-venv"
& "$env:TEMP\bqed-venv\Scripts\python.exe" -m pip install benchmark-qed
& "$env:TEMP\bqed-venv\Scripts\benchmark-qed.exe" data download podcast "$PWD\data\raw\podcast"
```

Tiền xử lý chuẩn hoá Unicode NFC, khoảng trắng và dấu nháy, đồng thời giữ nhãn người nói và nội dung có nghĩa. Nếu không cài được bộ mã hoá token, dự án ước lượng một token bằng bốn ký tự tiếng Anh và thông báo khi sử dụng.

## Cài đặt và khởi chạy

Yêu cầu Python 3.15, Docker Desktop và Ollama. Tải hai mô hình cục bộ dự án sử dụng:

```powershell
ollama pull qwen2.5:3b
ollama pull bge-m3
```

Đảm bảo dịch vụ Ollama đang chạy trước khi tạo embedding hoặc khởi chạy ứng dụng.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d neo4j
.\.venv\Scripts\python.exe -m pytest
```

Đặt mật khẩu Neo4j mạnh trong `.env`. Chạy các pha dữ liệu:

```powershell
.\.venv\Scripts\python.exe -m data.src.load_data --episodes 5
.\.venv\Scripts\python.exe -m data.src.preprocess
.\.venv\Scripts\python.exe -m data.src.eda
.\.venv\Scripts\python.exe -m data.src.build_chunks
```

`chunks_paper600.jsonl` dùng chunk 600 token, chồng lấn 100 token và làm đầu vào cho pipeline đồ thị cũng như điều kiện SS. Việc khảo sát kích thước chunk dựa trên Hit@4, MRR@4, khoảng tin cậy bootstrap và các câu hỏi có đáp án theo khoảng ký tự.

Chạy ứng dụng bằng `.\.venv\Scripts\python.exe -m frontend.app` hoặc `.\.venv\Scripts\waitress-serve.exe frontend.app:app`. Chế độ giả lập để kiểm tra giao diện bật bằng `USE_FAKE_SERVICE=1`.

## Findings của báo cáo cộng đồng

Trong cấu hình hiện tại, mô hình cục bộ được yêu cầu tạo từ một đến năm findings cho mỗi cộng đồng. Chưa xác minh được thiết lập này có khác bài báo hay không; cần đối chiếu PDF trước khi kết luận.

## Neo4j và đánh giá GraphRAG

`chunks_paper600.jsonl` là nguồn duy nhất để trích xuất đồ thị và làm điều kiện SS. Chạy pilot ba chunk trước, đọc ước tính thời gian rồi chỉ chạy đầy đủ khi cổng chi phí cho phép:

```powershell
.\.venv\Scripts\python.exe -m backend.indexing.pipeline
.\.venv\Scripts\python.exe -m backend.indexing.pipeline --full
.\.venv\Scripts\python.exe -m evaluate.generate_questions
.\.venv\Scripts\python.exe -m evaluate.generate_answers
```

C0 là cấp cộng đồng thô nhất. Cấp nào không có trong đồ thị sẽ không xuất hiện trong dịch vụ. Bộ câu hỏi sinh tự động chưa được người duyệt. Tài liệu của bài báo trong `evaluate/paper_reference.json` giữ `verified=false` cho tới khi đối chiếu PDF.

Đánh giá hiện tại chỉ gồm số đo khách quan, chỉ số thay thế và ví dụ định tính. Nhóm không thực hiện đánh giá chất lượng bằng giám khảo vì thiếu thời gian và tài nguyên. Chạy phép đo bằng:

```powershell
.\.venv\Scripts\python.exe -m evaluate.compare_cheap
```

Lệnh sử dụng câu trả lời đã lưu, Neo4j, `chunks_paper600.jsonl`, số liệu đồ thị và embedding bge-m3 từ Ollama cục bộ. Lệnh không gọi mô hình sinh. Cần Ollama và Neo4j đang chạy. Đầu ra gồm `evaluate/results/compare_cheap.json`, `evaluate/results/compare_cheap.md`, `evaluate/results/qualitative_examples.md`, `evaluate/results/figures/context_tokens.png` và `evaluate/results/figures/entity_mentions.png`. Báo cáo tổng hợp được ghi bằng `python -m evaluate.report` vào `evaluate/results/report.md`. Không diễn giải số lượng thực thể, độ dài hay độ đa dạng embedding như thước đo chất lượng câu trả lời.
