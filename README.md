# GraphRAG trên podcast

Dự án tái lập một phần Thí nghiệm 1 của bài *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* trên bản chép lời podcast tiếng Anh của BenchmarkQED.

## Nguồn dữ liệu

Dữ liệu podcast đặt trong `data/raw/podcast/`. Tải riêng bằng môi trường ảo bên ngoài dự án:

```powershell
python -m venv D:\bqed-venv
D:\bqed-venv\Scripts\python.exe -m pip install benchmark-qed
D:\bqed-venv\Scripts\benchmark-qed.exe data download podcast D:\graphrag-podcast\data\raw\podcast
```

Chương trình đọc các tệp JSON có trường `episode` và `text`. Tiền xử lý chuẩn hoá Unicode NFC, khoảng trắng và dấu nháy, đồng thời giữ nhãn người nói và nội dung có nghĩa. Nếu không cài được bộ mã hoá token, dự án ước lượng một token bằng bốn ký tự tiếng Anh và thông báo khi sử dụng.

## Cài đặt và khởi chạy

Yêu cầu Python 3.15, Docker Desktop và Ollama có `qwen2.5:3b` cùng `bge-m3`.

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

`chunks_paper600.jsonl` dùng chunk 600 token, chồng lấn 100 token, làm đầu vào đồ thị và điều kiện SS. `chunks.jsonl` dùng kích thước được chọn cho truy hồi đoạn. Việc chọn kích thước dựa trên Hit@4 và MRR@4, khoảng tin cậy bootstrap và các câu hỏi có đáp án theo khoảng ký tự.

Chạy ứng dụng bằng `.\.venv\Scripts\python.exe -m frontend.app` hoặc `.\.venv\Scripts\waitress-serve.exe frontend.app:app`. Chế độ giả lập để kiểm tra giao diện bật bằng `USE_FAKE_SERVICE=1`.

## Findings của báo cáo cộng đồng

Mô hình cục bộ có thể tạo từ một đến năm findings cho mỗi cộng đồng. Đây là mức nới so với thiết lập trong bài và cần được tính đến khi diễn giải kết quả.

## Thành viên

| Họ tên | GitHub ID | Phần phụ trách |
|---|---|---|
| Tôn Thất Bảo Văn |  |  |
| Nguyễn Duy Phúc |  |  |
