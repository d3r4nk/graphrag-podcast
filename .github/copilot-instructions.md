# Chỉ dẫn Copilot

Đây là dự án GraphRAG trên bản chép lời podcast tiếng Anh, dùng Ollama cục bộ và Neo4j.
Văn bản dành cho người dùng trong giao diện và báo cáo viết bằng tiếng Việt tự nhiên.

Khi chấm cặp câu trả lời, chỉ dùng `python -m evaluate.tools status`,
`next_pending`, `search_source`, `show_context`, `cypher_readonly` và
`record_verdict`. Không mở, đọc hoặc suy đoán nội dung
`evaluate/work/key.json`, `evaluate/answers/` hay `evaluate/results/`.
Không đoán điều kiện nào tương ứng với A hoặc B. Chấm tối đa năm cặp mỗi lượt,
kiểm chứng các tuyên bố bằng `search_source`, rồi lưu phán quyết bằng công cụ.

Mọi câu lệnh mô hình phải dùng dịch vụ Ollama cục bộ. Không dùng API trả phí.
